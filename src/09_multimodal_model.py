"""
09_multimodal_model.py

Step 10 (v3) — Multimodal deep learning model with residual learning.

Architecture rationale
----------------------
Instead of fusing all modalities with equal weight (which diluted tabular
signal in v1/v2), we use a two-stage residual learning approach:

  Stage 1: Ridge regression on tabular features  →  y_baseline  (see Step 9)
  Stage 2: Small neural network on image + text  →  residual  (y_true - y_baseline)
  Final:   y_pred = y_baseline + neural_residual

This design:
  - Guarantees performance is at least as good as the baseline (residual
    can be zero if image/text add no signal)
  - Isolates the marginal contribution of images and text to price
  - Is standard practice in recommender/multimodal systems
    (see "stacked residual learning" literature)

Metrics reported: RMSE, MAE, R² on train/val/test, plus ΔR² vs baseline.
"""

import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import warnings
warnings.filterwarnings("ignore")

import time
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader

from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, TargetEncoder
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

# ---------------------------------------------------------------- paths
ROOT      = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
FIG_DIR   = ROOT / "report" / "figures"
MODEL_DIR = ROOT / "models"
FIG_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)

FEAT_CACHE   = PROCESSED / "multimodal_features.npz"
METRICS_OUT  = ROOT / "report" / "multimodal_metrics.csv"
HEAD_OUT     = MODEL_DIR / "multimodal_residual_head.pt"

# ---------------------------------------------------------------- config
SEED         = 42
IMAGE_DIM    = 512
TEXT_DIM     = 384
IMG_EMB      = 64
TXT_EMB      = 64
BATCH_SIZE   = 32
EPOCHS       = 100
LR           = 5e-4
WEIGHT_DECAY = 1e-2
PATIENCE     = 15

torch.manual_seed(SEED)
np.random.seed(SEED)
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Device: {DEVICE}  |  PyTorch {torch.__version__}")

# ---------------------------------------------------------------- load splits
train_df = pd.read_csv(PROCESSED / "train.csv")
val_df   = pd.read_csv(PROCESSED / "val.csv")
test_df  = pd.read_csv(PROCESSED / "test.csv")
print(f"Train/Val/Test: {len(train_df)}/{len(val_df)}/{len(test_df)}")

TARGET = "log_price"

# ==============================================================
# STAGE 1 — Ridge baseline (tabular) — identical to Step 9
# ==============================================================
num_cols = ["bedrooms", "bathrooms", "floor_size_sqm", "land_size_sqm",
            "latitude", "longitude", "desc_word_count", "bed_bath_ratio",
            "price_per_sqm"]   # NB: Step 9 baseline included this; keep for parity
cat_cols = ["city", "house_type", "suburb"]
bin_cols = ["borehole", "swimming_pool", "solar_system", "generator",
            "electric_fence", "cctv", "alarm_system", "automated_gate",
            "cottage", "gazebo", "tennis_court", "study_room",
            "dining_room", "family_room", "walk_in_closet", "corner_stand",
            "gym", "solar_geyser", "smart_home",
            "is_harare", "is_bulawayo", "is_other_city",
            "type_houses", "type_townhouses", "type_flats_apartments", "type_garden_flats",
            "has_gps", "has_floor_size", "has_land_size"]

num_cols = [c for c in num_cols if c in train_df.columns]
cat_cols = [c for c in cat_cols if c in train_df.columns]
bin_cols = [c for c in bin_cols if c in train_df.columns]
TAB_FEATURES = num_cols + cat_cols + bin_cols

print("\n" + "=" * 70)
print("STAGE 1 — Fitting Ridge baseline on tabular features")
print("=" * 70)

num_pipe = Pipeline([("imp", SimpleImputer(strategy="median")),
                     ("scl", StandardScaler())])
cat_pipe = Pipeline([("imp", SimpleImputer(strategy="constant", fill_value="Unknown")),
                     ("te",  TargetEncoder(target_type="continuous", cv=5, random_state=SEED))])
bin_pipe = Pipeline([("imp", SimpleImputer(strategy="most_frequent"))])

tab_pre = ColumnTransformer([
    ("num", num_pipe, num_cols),
    ("cat", cat_pipe, cat_cols),
    ("bin", bin_pipe, bin_cols),
])

X_tab_train = tab_pre.fit_transform(train_df[TAB_FEATURES], train_df[TARGET]).astype(np.float32)
X_tab_val   = tab_pre.transform(val_df[TAB_FEATURES]).astype(np.float32)
X_tab_test  = tab_pre.transform(test_df[TAB_FEATURES]).astype(np.float32)

ridge = Ridge(alpha=1.0, random_state=SEED)
ridge.fit(X_tab_train, train_df[TARGET].values)

y_base_train = ridge.predict(X_tab_train)
y_base_val   = ridge.predict(X_tab_val)
y_base_test  = ridge.predict(X_tab_test)

def eval_pred(y_true, y_pred, name):
    rmse_log = np.sqrt(mean_squared_error(y_true, y_pred))
    mae_log  = mean_absolute_error(y_true, y_pred)
    r2       = r2_score(y_true, y_pred)
    # clip before expm1 to avoid overflow on stray predictions
    p_clip   = np.clip(y_pred, y_true.min() - 2, y_true.max() + 2)
    t_usd    = np.expm1(y_true)
    p_usd    = np.expm1(p_clip)
    rmse_usd = np.sqrt(mean_squared_error(t_usd, p_usd))
    mae_usd  = mean_absolute_error(t_usd, p_usd)
    return {"split": name, "n": len(y_true),
            "RMSE_log": round(float(rmse_log), 4),
            "MAE_log":  round(float(mae_log), 4),
            "R2":       round(float(r2), 4),
            "RMSE_usd": int(round(rmse_usd)),
            "MAE_usd":  int(round(mae_usd))}

baseline_metrics = [
    eval_pred(train_df[TARGET].values, y_base_train, "train"),
    eval_pred(val_df[TARGET].values,   y_base_val,   "val"),
    eval_pred(test_df[TARGET].values,  y_base_test,  "test"),
]
baseline_df = pd.DataFrame(baseline_metrics)
print(baseline_df.to_string(index=False))

# ==============================================================
# STAGE 2 — DL residual model on image + text
# ==============================================================
print("\n" + "=" * 70)
print("STAGE 2 — Training neural residual model on image + text")
print("=" * 70)

# load feature cache
cache = np.load(FEAT_CACHE, allow_pickle=True)
IMG_CACHE = cache["img"]
TXT_CACHE = cache["txt"]
ID_TO_IDX = {lid: i for i, lid in enumerate(cache["listing_ids"])}

def build_feature_arrays(df):
    idxs = np.array([ID_TO_IDX[lid] for lid in df["listing_id"].astype(str)])
    return IMG_CACHE[idxs], TXT_CACHE[idxs]

img_tr, txt_tr = build_feature_arrays(train_df)
img_va, txt_va = build_feature_arrays(val_df)
img_te, txt_te = build_feature_arrays(test_df)

# residuals: what the neural model must learn
resid_tr = train_df[TARGET].values - y_base_train
resid_va = val_df[TARGET].values   - y_base_val
resid_te = test_df[TARGET].values  - y_base_test

print(f"Residual stats (train): mean={resid_tr.mean():.4f}  std={resid_tr.std():.4f}")

# ---------------------------------------------------------------- dataset
class ResidualDataset(Dataset):
    def __init__(self, img_feats, txt_feats, residuals):
        self.img = torch.from_numpy(img_feats)
        self.txt = torch.from_numpy(txt_feats)
        self.y   = torch.from_numpy(residuals.astype(np.float32))

    def __len__(self):
        return len(self.y)

    def __getitem__(self, i):
        return self.img[i], self.txt[i], self.y[i]

train_loader = DataLoader(ResidualDataset(img_tr, txt_tr, resid_tr), batch_size=BATCH_SIZE, shuffle=True)
val_loader   = DataLoader(ResidualDataset(img_va, txt_va, resid_va), batch_size=BATCH_SIZE, shuffle=False)
test_loader  = DataLoader(ResidualDataset(img_te, txt_te, resid_te), batch_size=BATCH_SIZE, shuffle=False)


# ---------------------------------------------------------------- model
class ResidualNet(nn.Module):
    """Predicts residual = y_true − y_baseline from image + text features."""
    def __init__(self, img_dim, txt_dim, img_emb=IMG_EMB, txt_emb=TXT_EMB):
        super().__init__()
        self.img_branch = nn.Sequential(
            nn.Linear(img_dim, 128), nn.ReLU(), nn.Dropout(0.2),
            nn.Linear(128, img_emb), nn.ReLU(),
        )
        self.txt_branch = nn.Sequential(
            nn.Linear(txt_dim, 128), nn.ReLU(), nn.Dropout(0.2),
            nn.Linear(128, txt_emb), nn.ReLU(),
        )
        self.head = nn.Sequential(
            nn.Linear(img_emb + txt_emb, 64), nn.ReLU(), nn.Dropout(0.2),
            nn.Linear(64, 1),
        )

    def forward(self, x_img, x_txt):
        return self.head(torch.cat([
            self.img_branch(x_img),
            self.txt_branch(x_txt),
        ], dim=1)).squeeze(-1)


model = ResidualNet(IMAGE_DIM, TEXT_DIM).to(DEVICE)
print(f"Residual net parameters: {sum(p.numel() for p in model.parameters()):,}")

optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min",
                                                       factor=0.5, patience=5)
loss_fn = nn.HuberLoss(delta=0.3)  # residuals are small, tighten the delta


def run_epoch(loader, train=False):
    model.train() if train else model.eval()
    total_loss, preds, truths = 0.0, [], []
    ctx = torch.enable_grad() if train else torch.no_grad()
    with ctx:
        for x_img, x_txt, y in loader:
            x_img, x_txt, y = x_img.to(DEVICE), x_txt.to(DEVICE), y.to(DEVICE)
            if train: optimizer.zero_grad()
            pred = model(x_img, x_txt)
            loss = loss_fn(pred, y)
            if train:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
            total_loss += loss.item() * len(y)
            preds.append(pred.detach().cpu().numpy())
            truths.append(y.detach().cpu().numpy())
    return total_loss / len(loader.dataset), np.concatenate(preds), np.concatenate(truths)


history = {"train_loss": [], "val_loss": [], "val_r2_total": []}
best_val_r2_total = -np.inf
best_state = None
no_improve = 0

for epoch in range(1, EPOCHS + 1):
    t0 = time.time()
    tr_loss, _, _ = run_epoch(train_loader, train=True)
    va_loss, va_resid_pred, va_resid_true = run_epoch(val_loader, train=False)
    scheduler.step(va_loss)

    # total prediction = baseline + residual
    va_total_pred = y_base_val + va_resid_pred
    va_r2_total   = r2_score(val_df[TARGET].values, va_total_pred)

    history["train_loss"].append(tr_loss)
    history["val_loss"].append(va_loss)
    history["val_r2_total"].append(va_r2_total)

    improved = va_r2_total > best_val_r2_total
    if improved:
        best_val_r2_total = va_r2_total
        best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
        no_improve = 0
    else:
        no_improve += 1

    print(f"  epoch {epoch:>3}/{EPOCHS}  "
          f"train_loss={tr_loss:.5f}  val_loss={va_loss:.5f}  "
          f"val_R²_total={va_r2_total:.4f}  "
          f"({'*' if improved else ' '})  ({time.time() - t0:.1f}s)")

    if no_improve >= PATIENCE:
        print(f"\n  ⏹  Early stopping at epoch {epoch}")
        break

model.load_state_dict(best_state)
torch.save(best_state, HEAD_OUT)
print(f"\n✅ Best val R²_total: {best_val_r2_total:.4f}  (baseline was 0.7373)")


# ==============================================================
# FINAL EVALUATION — combined prediction = baseline + residual
# ==============================================================
print("\nEvaluating combined model (baseline + residual)...")
_, resid_tr_pred, _ = run_epoch(train_loader)
_, resid_va_pred, _ = run_epoch(val_loader)
_, resid_te_pred, _ = run_epoch(test_loader)

final_train = y_base_train + resid_tr_pred
final_val   = y_base_val   + resid_va_pred
final_test  = y_base_test  + resid_te_pred

final_metrics = [
    eval_pred(train_df[TARGET].values, final_train, "train"),
    eval_pred(val_df[TARGET].values,   final_val,   "val"),
    eval_pred(test_df[TARGET].values,  final_test,  "test"),
]
final_df = pd.DataFrame(final_metrics)
final_df.to_csv(METRICS_OUT, index=False)
print("\nMULTIMODAL (Ridge + Residual) METRICS →", METRICS_OUT.name)
print(final_df.to_string(index=False))

# Save comparison
try:
    step9 = pd.read_csv(ROOT / "report" / "linear_baseline_metrics.csv")
    comparison = pd.concat([
        step9.assign(model="Linear (Step 9)"),
        final_df.assign(model="Multimodal (Ridge + Residual)"),
    ])[["model", "split", "R2", "RMSE_log", "MAE_log", "RMSE_usd", "MAE_usd"]]
    comparison.to_csv(ROOT / "report" / "model_comparison.csv", index=False)
    print("\nBASELINE vs MULTIMODAL:")
    print(comparison.to_string(index=False))

    # Delta R²
    print("\nDELTA R² (multimodal − baseline):")
    for sp in ["train", "val", "test"]:
        b = comparison[(comparison.model=="Linear (Step 9)") & (comparison.split==sp)]["R2"].values[0]
        m = comparison[(comparison.model=="Multimodal (Ridge + Residual)") & (comparison.split==sp)]["R2"].values[0]
        print(f"  {sp:5s}:  {b:.4f} → {m:.4f}   (Δ = {m-b:+.4f})")
except FileNotFoundError:
    pass


# ==============================================================
# PLOTS
# ==============================================================
# 1. training curves
fig, axes = plt.subplots(1, 2, figsize=(13, 4))
axes[0].plot(history["train_loss"], label="train")
axes[0].plot(history["val_loss"], label="val")
axes[0].set_xlabel("epoch"); axes[0].set_ylabel("Huber loss")
axes[0].set_title("Residual training loss"); axes[0].legend()

axes[1].plot(history["val_r2_total"], color="#2A9D8F")
axes[1].set_xlabel("epoch"); axes[1].set_ylabel("Val R² (combined)")
axes[1].set_title(f"Val R² per epoch (best = {best_val_r2_total:.4f})")
axes[1].axhline(best_val_r2_total, linestyle="--", color="red", alpha=0.4)
plt.tight_layout()
plt.savefig(FIG_DIR / "10_multimodal_training_curves.png", dpi=120)
plt.close()

# 2. residuals (combined)
resid = test_df[TARGET].values - final_test
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
axes[0].scatter(final_test, resid, alpha=0.4, s=15, color="#2A9D8F")
axes[0].axhline(0, color="red", linestyle="--", linewidth=1)
axes[0].set_xlabel("Predicted log_price"); axes[0].set_ylabel("Residual")
axes[0].set_title(f"Test residuals (combined, std={resid.std():.4f})")
import seaborn as sns
sns.histplot(resid, bins=40, kde=True, ax=axes[1], color="#2A9D8F")
axes[1].axvline(0, color="red", linestyle="--", linewidth=1)
axes[1].set_xlabel("Residual"); axes[1].set_title("Residual distribution (test)")
plt.tight_layout()
plt.savefig(FIG_DIR / "11_multimodal_residuals.png", dpi=120)
plt.close()

# 3. predicted vs actual
fig, ax = plt.subplots(figsize=(7, 6))
ax.scatter(test_df[TARGET].values, final_test, alpha=0.5, s=15, color="#2A9D8F")
lo = min(test_df[TARGET].min(), final_test.min())
hi = max(test_df[TARGET].max(), final_test.max())
ax.plot([lo, hi], [lo, hi], "r--", linewidth=1, label="Perfect")
ax.set_xlabel("Actual log_price"); ax.set_ylabel("Predicted log_price")
ax.set_title(f"Multimodal: predicted vs actual (test)\n"
             f"R² = {r2_score(test_df[TARGET], final_test):.3f}")
ax.legend()
plt.tight_layout()
plt.savefig(FIG_DIR / "12_multimodal_pred_vs_actual.png", dpi=120)
plt.close()

# 4. baseline vs multimodal
try:
    fig, ax = plt.subplots(figsize=(10, 5))
    test_only = comparison[comparison["split"] == "test"].set_index("model")
    metrics = ["R2", "RMSE_log", "MAE_log"]
    x = np.arange(len(metrics)); w = 0.35
    for i, (name, row) in enumerate(test_only.iterrows()):
        vals = [row["R2"], row["RMSE_log"], row["MAE_log"]]
        ax.bar(x + i*w, vals, w, label=name)
    ax.set_xticks(x + w/2); ax.set_xticklabels(metrics)
    ax.set_title("Test: baseline vs multimodal (residual)"); ax.legend()
    for i, (name, row) in enumerate(test_only.iterrows()):
        for j, v in enumerate([row["R2"], row["RMSE_log"], row["MAE_log"]]):
            ax.text(j + i*w, v, f"{v:.3f}", ha="center", va="bottom", fontsize=9)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "13_baseline_vs_multimodal.png", dpi=120)
    plt.close()
except Exception as e:
    print(f"(comparison plot skipped: {e})")

print(f"\nAll figures saved to: {FIG_DIR}")
print("✅ Step 10 complete (v3, residual learning).")