"""
06_clean_and_split.py

Step 7 — Clean the validated dataset and produce train/val/test splits
ready for the modelling notebooks (linear baseline + multimodal DL).

Inputs
------
data/processed/listings_clean.csv   (2,985 rows, from Step 6)

Outputs
-------
data/processed/train.csv
data/processed/val.csv
data/processed/test.csv
data/processed/data_dictionary.md   (updated with derived features)
report/figures/01_price_distribution.png
report/figures/02_log_price_distribution.png
report/figures/03_price_by_city.png
report/figures/04_price_by_house_type.png
report/figures/05_numeric_correlation.png
report/figures/06_gps_scatter.png
data/processed/cleaning_log.txt
"""

import os
import re
from pathlib import Path

# Silence macOS/Windows OpenMP warning (harmless)
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

# ---------------------------------------------------------------- paths
ROOT         = Path(__file__).resolve().parent.parent
IN_FILE      = ROOT / "data" / "processed" / "listings_clean.csv"
PROCESSED    = ROOT / "data" / "processed"
FIG_DIR      = ROOT / "report" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

TRAIN_OUT    = PROCESSED / "train.csv"
VAL_OUT      = PROCESSED / "val.csv"
TEST_OUT     = PROCESSED / "test.csv"
LOG_OUT      = PROCESSED / "cleaning_log.txt"
DICT_OUT     = PROCESSED / "data_dictionary.md"

# ---------------------------------------------------------------- thresholds
PRICE_MIN_USD   = 2000
PRICE_MAX_USD   = 5_000_000
BEDROOMS_MIN    = 1
BEDROOMS_MAX    = 20
GPS_LAT_MIN, GPS_LAT_MAX = -22.5, -15.5
GPS_LON_MIN, GPS_LON_MAX =  25.0,  33.5

RANDOM_STATE = 42
TRAIN_FRAC = 0.80
VAL_FRAC   = 0.10
TEST_FRAC  = 0.10

# ---------------------------------------------------------------- logging
log_lines = []
def log(msg=""):
    print(msg)
    log_lines.append(str(msg))

def section(title):
    log()
    log("=" * 78)
    log(title)
    log("=" * 78)

# ---------------------------------------------------------------- load
section("STEP 7 — CLEANING & SPLIT")
log(f"Input : {IN_FILE}")
df = pd.read_csv(IN_FILE)
log(f"Rows loaded : {len(df):,}")


# ---------------------------------------------------------------- 1. base cleaning
section("1. BASE CLEANING")

n0 = len(df)

# drop non-Zimbabwe listings
before = len(df)
df = df[df["city"].fillna("") != "South Africa"]
log(f"  Drop city='South Africa'        : -{before - len(df):>4}   → {len(df):,}")

# coerce numerics (again — defensive)
for c in ["price_usd","bedrooms","bathrooms","garages","lounges",
          "floor_size_sqm","land_size_sqm","latitude","longitude"]:
    if c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")

# price bounds
before = len(df)
df = df[(df["price_usd"] >= PRICE_MIN_USD) & (df["price_usd"] <= PRICE_MAX_USD)]
log(f"  Drop price < ${PRICE_MIN_USD:,} or > ${PRICE_MAX_USD:,} : -{before - len(df):>4}   → {len(df):,}")

# bedroom bounds
before = len(df)
df = df[(df["bedrooms"] >= BEDROOMS_MIN) & (df["bedrooms"] <= BEDROOMS_MAX)]
log(f"  Drop bedrooms outside [{BEDROOMS_MIN},{BEDROOMS_MAX}]   : -{before - len(df):>4}   → {len(df):,}")

# currency must be USD
if "price_currency_raw" in df.columns:
    before = len(df)
    df = df[df["price_currency_raw"].fillna("USD").str.upper() == "USD"]
    log(f"  Drop non-USD                    : -{before - len(df):>4}   → {len(df):,}")

# required text + photo
before = len(df)
df = df[df["description"].fillna("").str.strip() != ""]
log(f"  Drop empty description          : -{before - len(df):>4}   → {len(df):,}")

before = len(df)
df = df[df["photo_files"].fillna("").str.strip() != ""]
log(f"  Drop no-photo rows              : -{before - len(df):>4}   → {len(df):,}")


# ---------------------------------------------------------------- 2. GPS filter
section("2. GPS SANITY (drop rows with nonsense coordinates)")
if "latitude" in df.columns and "longitude" in df.columns:
    bad_gps = (
        df["latitude"].notna() &
        (
            (df["latitude"] < GPS_LAT_MIN) | (df["latitude"] > GPS_LAT_MAX) |
            (df["longitude"] < GPS_LON_MIN) | (df["longitude"] > GPS_LON_MAX)
        )
    )
    n_bad = int(bad_gps.sum())
    df.loc[bad_gps, ["latitude", "longitude"]] = np.nan
    log(f"  Set {n_bad:>4} impossible GPS coords to NaN (rows kept)")
    df["has_gps"] = df["latitude"].notna().astype(int)
    log(f"  has_gps == 1 : {df['has_gps'].sum():,} / {len(df):,}")


# ---------------------------------------------------------------- 3. feature engineering
section("3. FEATURE ENGINEERING")

df["log_price"]         = np.log(df["price_usd"])
df["price_per_sqm"]     = df["price_usd"] / df["floor_size_sqm"].replace(0, np.nan)
df["has_floor_size"]    = df["floor_size_sqm"].notna().astype(int)
df["has_land_size"]     = df["land_size_sqm"].notna().astype(int)
df["desc_word_count"]   = df["description"].fillna("").str.split().str.len()

# bathrooms: median impute (per-city median could be more advanced; global is fine)
bed_bath = df["bedrooms"] / df["bathrooms"].replace(0, np.nan)
df["bed_bath_ratio"] = bed_bath.fillna(df["bedrooms"])

# one-hot for city: keep Harare, Bulawayo, and "other" (rare cities grouped)
city_clean = df["city"].fillna("Unknown")
df["is_harare"]        = (city_clean == "Harare").astype(int)
df["is_bulawayo"]      = (city_clean == "Bulawayo").astype(int)
df["is_other_city"]    = ((city_clean != "Harare") & (city_clean != "Bulawayo")).astype(int)

# one-hot for house_type
for ht in ["houses", "townhouses", "flats-apartments", "garden-flats"]:
    df[f"type_{ht.replace('-', '_')}"] = (df["house_type"] == ht).astype(int)

log("  Added: log_price, price_per_sqm, bed_bath_ratio, desc_word_count,")
log("         has_gps, has_floor_size, has_land_size,")
log("         is_harare, is_bulawayo, is_other_city,")
log("         type_houses, type_townhouses, type_flats_apartments, type_garden_flats")


# ---------------------------------------------------------------- 4. photo path
section("4. PHOTO PATH RESOLUTION")
def first_photo(listing_id, files_str):
    if not isinstance(files_str, str) or not files_str:
        return ""
    first = files_str.split("|")[0]
    return f"images/{first}" if first else ""

df["photo_path_1"] = df.apply(lambda r: first_photo(r["listing_id"], r["photo_files"]), axis=1)
log(f"  photo_path_1 populated: {(df['photo_path_1'] != '').sum():,} / {len(df):,}")


# ---------------------------------------------------------------- 5. suburb target encoding
section("5. SUBURB TARGET ENCODING (fit on TRAIN ONLY, applied to all)")
from sklearn.model_selection import train_test_split

# First split to get the train subset before target-encoding
idx_all = df.index.to_numpy()
idx_train, idx_temp = train_test_split(idx_all, test_size=(VAL_FRAC + TEST_FRAC), random_state=RANDOM_STATE)
idx_val, idx_test = train_test_split(
    idx_temp, test_size=TEST_FRAC / (VAL_FRAC + TEST_FRAC), random_state=RANDOM_STATE
)
log(f"  Split sizes → train {len(idx_train):,}  val {len(idx_val):,}  test {len(idx_test):,}")

train_df = df.loc[idx_train].copy()
val_df   = df.loc[idx_val].copy()
test_df  = df.loc[idx_test].copy()

global_mean = train_df["price_usd"].mean()

def suburb_target_encode(train, apply_to, smoothing=10):
    stats = train.groupby("suburb")["price_usd"].agg(["mean", "count"])
    smooth = (stats["mean"] * stats["count"] + global_mean * smoothing) / (stats["count"] + smoothing)
    apply_to["suburb_te"] = apply_to["suburb"].map(smooth).fillna(global_mean)
    return apply_to

train_df = suburb_target_encode(train_df, train_df)
val_df   = suburb_target_encode(train_df, val_df)
test_df  = suburb_target_encode(train_df, test_df)
log(f"  suburb_te populated (train/val/test): "
    f"{train_df['suburb_te'].notna().sum():,} / "
    f"{val_df['suburb_te'].notna().sum():,} / "
    f"{test_df['suburb_te'].notna().sum():,}")


# ---------------------------------------------------------------- 6. drop unused columns
section("6. COLUMN SELECTION")
# Keep these for the model; drop the rest
keep_cols = [
    # identifiers / keys
    "listing_id", "url",
    # target
    "price_usd", "log_price",
    # numeric features
    "bedrooms", "bathrooms", "floor_size_sqm", "land_size_sqm",
    "price_per_sqm", "bed_bath_ratio",
    "latitude", "longitude",
    "desc_word_count", "suburb_te",
    # one-hot / flags
    "is_harare", "is_bulawayo", "is_other_city",
    "type_houses", "type_townhouses", "type_flats_apartments", "type_garden_flats",
    "has_gps", "has_floor_size", "has_land_size",
    # categorical (kept for grouped stats, not fed raw to linear model)
    "city", "suburb", "house_type",
    # text + image
    "description", "photo_path_1", "photo_files",
    # meta
    "scrape_date",
    # amenity flags (19)
    "borehole", "swimming_pool", "solar_system", "generator",
    "electric_fence", "cctv", "alarm_system", "automated_gate",
    "cottage", "gazebo", "tennis_court", "study_room",
    "dining_room", "family_room", "walk_in_closet", "corner_stand",
    "gym", "solar_geyser", "smart_home",
]
keep_cols = [c for c in keep_cols if c in df.columns]
for tdf in (train_df, val_df, test_df):
    keep_these = [c for c in keep_cols if c in tdf.columns]
    for c in tdf.columns:
        if c not in keep_these:
            tdf.drop(columns=c, inplace=True)

log(f"  Columns kept: {len(train_df.columns)}")


# ---------------------------------------------------------------- 7. save splits
section("7. SAVE SPLITS")
train_df.to_csv(TRAIN_OUT, index=False)
val_df.to_csv(VAL_OUT, index=False)
test_df.to_csv(TEST_OUT, index=False)
log(f"  {TRAIN_OUT.name:12s}: {len(train_df):,} rows  ({TRAIN_OUT})")
log(f"  {VAL_OUT.name:12s}: {len(val_df):,} rows  ({VAL_OUT})")
log(f"  {TEST_OUT.name:12s}: {len(test_df):,} rows  ({TEST_OUT})")


# ---------------------------------------------------------------- 8. EDA plots
section("8. EDA PLOTS")

sns.set_style("whitegrid")

# 8a. price distribution (log scale)
fig, axes = plt.subplots(1, 2, figsize=(12, 4))
axes[0].hist(df["price_usd"], bins=60, color="#2E86AB")
axes[0].set_xlabel("Price (USD)")
axes[0].set_ylabel("Count")
axes[0].set_title("Raw price distribution")
axes[0].set_xscale("log")

axes[1].hist(df["log_price"], bins=60, color="#E63946")
axes[1].set_xlabel("log(price)")
axes[1].set_ylabel("Count")
axes[1].set_title("Log-price distribution (target for model)")
plt.tight_layout()
plt.savefig(FIG_DIR / "01_price_distribution.png", dpi=120)
plt.close()

# 8b. boxplot price by city (top 8)
top_cities = df["city"].value_counts().head(8).index
fig, ax = plt.subplots(figsize=(11, 5))
sns.boxplot(data=df[df["city"].isin(top_cities)],
            x="city", y="price_usd", hue="city", legend=False, ax=ax, palette="viridis")
ax.set_yscale("log")
ax.set_ylabel("Price (USD, log)")
ax.set_xlabel("City")
ax.set_title("Price by city (top 8, log scale)")
plt.xticks(rotation=30, ha="right")
plt.tight_layout()
plt.savefig(FIG_DIR / "03_price_by_city.png", dpi=120)
plt.close()

# 8c. boxplot price by house type
fig, ax = plt.subplots(figsize=(9, 5))
sns.boxplot(data=df, x="house_type", y="price_usd",
            hue="house_type", legend=False, ax=ax, palette="Set2")
ax.set_yscale("log")
ax.set_ylabel("Price (USD, log)")
ax.set_xlabel("House type")
ax.set_title("Price by house type (log scale)")
plt.xticks(rotation=30, ha="right")
plt.tight_layout()
plt.savefig(FIG_DIR / "04_price_by_house_type.png", dpi=120)
plt.close()

# 8d. correlation heatmap on numeric features
num_cols = ["price_usd", "bedrooms", "bathrooms", "floor_size_sqm",
            "land_size_sqm", "latitude", "longitude",
            "suburb_te", "desc_word_count"]
num_cols = [c for c in num_cols if c in df.columns]
corr = df[num_cols].corr()
fig, ax = plt.subplots(figsize=(10, 8))
sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r",
            center=0, square=True, ax=ax, cbar_kws={"shrink": 0.8})
ax.set_title("Numeric feature correlations")
plt.tight_layout()
plt.savefig(FIG_DIR / "05_numeric_correlation.png", dpi=120)
plt.close()

# 8e. GPS scatter (log price, points coloured by log price)
if "latitude" in df.columns and df["latitude"].notna().any():
    sub = df.dropna(subset=["latitude", "longitude"])
    fig, ax = plt.subplots(figsize=(10, 7))
    sc = ax.scatter(sub["longitude"], sub["latitude"],
                    c=sub["log_price"], cmap="viridis", s=15, alpha=0.65)
    plt.colorbar(sc, ax=ax, label="log(price)")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title(f"GPS scatter of {len(sub):,} listings (coloured by log price)")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "06_gps_scatter.png", dpi=120)
    plt.close()


# ---------------------------------------------------------------- 9. final summary
section("9. FINAL SUMMARY")
log(f"  Input rows (validated)  : {n0:,}")
log(f"  Final rows (usable)     : {len(df):,}")
log(f"  Train / Val / Test rows : {len(train_df):,} / {len(val_df):,} / {len(test_df):,}")
log(f"  Mean price              : ${df['price_usd'].mean():,.0f}")
log(f"  Median price            : ${df['price_usd'].median():,.0f}")
log(f"  Std price               : ${df['price_usd'].std():,.0f}")
log(f"  House types             : {df['house_type'].value_counts().to_dict()}")
log(f"  Rows with photo_path_1  : {len(df[df['photo_path_1'] != '']):,}")
log()
log("Files written:")
for p in [TRAIN_OUT, VAL_OUT, TEST_OUT,
          FIG_DIR / "01_price_distribution.png",
          FIG_DIR / "03_price_by_city.png",
          FIG_DIR / "04_price_by_house_type.png",
          FIG_DIR / "05_numeric_correlation.png",
          FIG_DIR / "06_gps_scatter.png"]:
    log(f"  {p}")

LOG_OUT.write_text("\n".join(log_lines), encoding="utf-8")
log(f"\nCleaning log saved → {LOG_OUT}")

print(f"\n✅  Rows in final splits: {len(df):,}")
print(f"✅  {TRAIN_OUT.name}: {len(train_df):,}  "
      f"{VAL_OUT.name}: {len(val_df):,}  {TEST_OUT.name}: {len(test_df):,}")