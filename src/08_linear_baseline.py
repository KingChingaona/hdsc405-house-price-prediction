"""
08_linear_baseline.py

Step 9 — Linear regression baseline (Ridge with TargetEncoder for suburb).

Target: log_price  (log(price_usd))
Split:  train.csv / val.csv / test.csv  (from Step 7)
Outputs:
  report/linear_baseline_metrics.csv
  report/figures/07_linear_residuals.png
  report/figures/08_linear_coefs.png
  report/figures/09_linear_pred_vs_actual.png
"""

import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from pathlib import Path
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
REPORT    = ROOT / "report"
FIG_DIR.mkdir(parents=True, exist_ok=True)

METRICS_OUT = REPORT / "linear_baseline_metrics.csv"

# ---------------------------------------------------------------- load
train = pd.read_csv(PROCESSED / "train.csv")
val   = pd.read_csv(PROCESSED / "val.csv")
test  = pd.read_csv(PROCESSED / "test.csv")
print(f"Train / Val / Test: {len(train):,} / {len(val):,} / {len(test):,}")


# ---------------------------------------------------------------- feature groups
TARGET = "log_price"

# numeric continuous
num_continuous = [
    "bedrooms", "bathrooms", "floor_size_sqm", "land_size_sqm",
    "latitude", "longitude", "desc_word_count", "bed_bath_ratio",
    "price_per_sqm",
]
# categorical → TargetEncoder
cat_cols = ["city", "house_type", "suburb"]

# binary flags — pass through as-is (already 0/1)
binary_cols = [
    "borehole", "swimming_pool", "solar_system", "generator",
    "electric_fence", "cctv", "alarm_system", "automated_gate",
    "cottage", "gazebo", "tennis_court", "study_room",
    "dining_room", "family_room", "walk_in_closet", "corner_stand",
    "gym", "solar_geyser", "smart_home",
    "is_harare", "is_bulawayo", "is_other_city",
    "type_houses", "type_townhouses", "type_flats_apartments", "type_garden_flats",
    "has_gps", "has_floor_size", "has_land_size",
]

# keep only columns that actually exist
num_continuous = [c for c in num_continuous if c in train.columns]
cat_cols       = [c for c in cat_cols       if c in train.columns]
binary_cols    = [c for c in binary_cols    if c in train.columns]

FEATURES = num_continuous + cat_cols + binary_cols
print(f"Feature groups: num={len(num_continuous)}  cat={len(cat_cols)}  binary={len(binary_cols)}  total={len(FEATURES)}")


# ---------------------------------------------------------------- pipeline
num_pipe = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale",  StandardScaler()),
])

cat_pipe = Pipeline([
    ("impute", SimpleImputer(strategy="constant", fill_value="Unknown")),
    ("te",     TargetEncoder(target_type="continuous", cv=5, random_state=42)),
])

bin_pipe = Pipeline([
    ("impute", SimpleImputer(strategy="most_frequent")),
])

pre = ColumnTransformer(
    transformers=[
        ("num", num_pipe, num_continuous),
        ("cat", cat_pipe, cat_cols),
        ("bin", bin_pipe, binary_cols),
    ],
    remainder="drop",
)

pipeline = Pipeline([
    ("pre",   pre),
    ("model", Ridge(alpha=1.0, random_state=42)),
])

# ---------------------------------------------------------------- fit on train
X_train = train[FEATURES]
y_train = train[TARGET]
X_val   = val[FEATURES]
y_val   = val[TARGET]
X_test  = test[FEATURES]
y_test  = test[TARGET]

print("\nFitting Ridge baseline (with 5-fold TargetEncoder)...")
pipeline.fit(X_train, y_train)
print("  ✅ fitted")

# ---------------------------------------------------------------- metrics
def evaluate(y_true_log, y_pred_log, name):
    rmse_log = np.sqrt(mean_squared_error(y_true_log, y_pred_log))
    mae_log  = mean_absolute_error(y_true_log, y_pred_log)
    r2       = r2_score(y_true_log, y_pred_log)
    # USD equivalents: convert by exp and compare to actual
    y_true_usd = np.expm1(y_true_log)
    y_pred_usd = np.expm1(y_pred_log)
    rmse_usd = np.sqrt(mean_squared_error(y_true_usd, y_pred_usd))
    mae_usd  = mean_absolute_error(y_true_usd, y_pred_usd)
    return {
        "split":     name,
        "n":         len(y_true_log),
        "RMSE_log":  round(rmse_log, 4),
        "MAE_log":   round(mae_log, 4),
        "R2":        round(r2, 4),
        "RMSE_usd":  int(round(rmse_usd)),
        "MAE_usd":   int(round(mae_usd)),
    }

metrics = []
for split_name, X, y in [("train", X_train, y_train),
                         ("val",   X_val,   y_val),
                         ("test",  X_test,  y_test)]:
    pred_log = pipeline.predict(X)
    metrics.append(evaluate(y, pred_log, split_name))

metrics_df = pd.DataFrame(metrics)
metrics_df.to_csv(METRICS_OUT, index=False)
print(f"\nMETRICS → {METRICS_OUT.name}")
print(metrics_df.to_string(index=False))


# ---------------------------------------------------------------- feature coefficients
print("\nExtracting coefficients...")
pre_fitted = pipeline.named_steps["pre"]
model_fitted = pipeline.named_steps["model"]

feature_names = []
for name, trans, cols in pre_fitted.transformers_:
    if name == "remainder":
        continue
    if name == "cat":
        feature_names.extend([f"{c}_TE" for c in cols])
    else:
        feature_names.extend(cols)

coefs = pd.Series(model_fitted.coef_, index=feature_names).sort_values()
print("\nTop negative coefficients (price-lowering):")
print(coefs.head(10).round(4).to_string())
print("\nTop positive coefficients (price-raising):")
print(coefs.tail(10).round(4).to_string())


# ---------------------------------------------------------------- plots
# 1. residuals on test
test_pred = pipeline.predict(X_test)
resid = y_test - test_pred

fig, axes = plt.subplots(1, 2, figsize=(12, 4))
axes[0].scatter(test_pred, resid, alpha=0.4, color="#2E86AB", s=15)
axes[0].axhline(0, color="red", linestyle="--", linewidth=1)
axes[0].set_xlabel("Predicted log_price")
axes[0].set_ylabel("Residual (actual − predicted)")
axes[0].set_title(f"Residuals on test set  (mean={resid.mean():.4f}, std={resid.std():.4f})")

sns.histplot(resid, bins=40, kde=True, ax=axes[1], color="#2E86AB")
axes[1].axvline(0, color="red", linestyle="--", linewidth=1)
axes[1].set_xlabel("Residual")
axes[1].set_title("Residual distribution on test set")
plt.tight_layout()
plt.savefig(FIG_DIR / "07_linear_residuals.png", dpi=120)
plt.close()

# 2. predicted vs actual
fig, ax = plt.subplots(figsize=(7, 6))
ax.scatter(y_test, test_pred, alpha=0.5, s=15, color="#2E86AB")
lo, hi = min(y_test.min(), test_pred.min()), max(y_test.max(), test_pred.max())
ax.plot([lo, hi], [lo, hi], "r--", linewidth=1, label="Perfect prediction")
ax.set_xlabel("Actual log_price")
ax.set_ylabel("Predicted log_price")
ax.set_title(f"Linear baseline: predicted vs actual (test)\n"
             f"R² = {r2_score(y_test, test_pred):.3f}, "
             f"RMSE = {np.sqrt(mean_squared_error(y_test, test_pred)):.3f}")
ax.legend()
plt.tight_layout()
plt.savefig(FIG_DIR / "09_linear_pred_vs_actual.png", dpi=120)
plt.close()

# 3. top 20 coefficients bar chart
coefs_plot = pd.concat([coefs.head(10), coefs.tail(10)])
fig, ax = plt.subplots(figsize=(10, 8))
colors = ["#E63946" if v < 0 else "#2A9D8F" for v in coefs_plot.values]
ax.barh(coefs_plot.index, coefs_plot.values, color=colors)
ax.axvline(0, color="black", linewidth=0.8)
ax.set_xlabel("Coefficient (effect on log_price, standardized)")
ax.set_title("Ridge coefficients — top 10 positive and negative")
plt.tight_layout()
plt.savefig(FIG_DIR / "08_linear_coefs.png", dpi=120)
plt.close()

print(f"\nFigures saved to: {FIG_DIR}")
print(f"  → 07_linear_residuals.png")
print(f"  → 08_linear_coefs.png")
print(f"  → 09_linear_pred_vs_actual.png")

print("\n✅ Step 9 complete.")