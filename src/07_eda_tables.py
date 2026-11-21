"""
07_eda_tables.py

Step 8 — Produce the textual EDA tables for the report.

Inputs
------
data/processed/train.csv, val.csv, test.csv (from Step 7)

Outputs
-------
report/tables.md
report/tables/01_overview.csv
report/tables/02_numeric_descriptives.csv
report/tables/03_categorical_distribution.csv
report/tables/04_correlations_with_log_price.csv
report/tables/05_missing_data.csv
report/tables/06_price_by_city_and_type.csv
"""

import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "report"
TABLE_DIR = REPORT_DIR / "tables"
TABLE_DIR.mkdir(parents=True, exist_ok=True)
MD_OUT = REPORT_DIR / "tables.md"

# pip requirement: tabulate (for DataFrame.to_markdown)
try:
    import tabulate  # noqa: F401
except ImportError:
    raise SystemExit(
        "Missing dependency `tabulate`. Install with:\n"
        "    python -m pip install tabulate"
    )

# ---------------------------------------------------------------- load
train = pd.read_csv(PROCESSED / "train.csv")
val   = pd.read_csv(PROCESSED / "val.csv")
test  = pd.read_csv(PROCESSED / "test.csv")
df    = pd.concat([train, val, test], ignore_index=True)

md = []
def section(title): md.append(f"\n## {title}\n")
def md_table(df_):  md.append(df_.to_markdown(index=False) + "\n")

print(f"Combined rows: {len(df):,}\n")

# ---------------------------------------------------------------- table 1 — overview
section("Table 1 — Dataset overview")
n_num = df.select_dtypes(include=[np.number]).shape[1]
n_cat = df.select_dtypes(include=["object"]).shape[1]
overview = pd.DataFrame([
    ["Total listings (clean)",   f"{len(df):,}",                        "After Step 7 cleaning"],
    ["Train / Val / Test",        f"{len(train):,} / {len(val):,} / {len(test):,}", "80/10/10 split, random_state=42"],
    ["Numeric features",          n_num,                                "Continuous + binary flags"],
    ["Categorical/text features", n_cat,                                "city, suburb, house_type, description, photo paths"],
    ["Photos available",          int((df['photo_path_1'].fillna('') != '').sum()), "Every listing has ≥1 photo"],
    ["GPS coordinates present",   int(df['has_gps'].sum()),            "Zimbabwe bounding box filter applied"],
    ["Source",                    "property.co.zw",                     "Sitemap + live pagination + city paths"],
    ["Collection period",         f"{df['scrape_date'].min()} → {df['scrape_date'].max()}", "Recorded per listing"],
], columns=["Attribute", "Value", "Notes"])
overview.to_csv(TABLE_DIR / "01_overview.csv", index=False)
md_table(overview)

# ---------------------------------------------------------------- table 2 — numeric descriptives
section("Table 2 — Numeric descriptives")
num_cols = ["price_usd", "log_price", "bedrooms", "bathrooms",
            "floor_size_sqm", "land_size_sqm", "desc_word_count", "suburb_te"]
num_cols = [c for c in num_cols if c in df.columns]
desc = df[num_cols].describe(percentiles=[.25, .5, .75, .95]).T.reset_index()
desc = desc.rename(columns={"index": "variable"})
desc.to_csv(TABLE_DIR / "02_numeric_descriptives.csv", index=False)
md_table(desc.round(2))

# ---------------------------------------------------------------- table 3 — categorical
section("Table 3 — Categorical distribution")
rows = []
for c in ["city", "house_type"]:
    if c not in df.columns: continue
    vc = df[c].fillna("(missing)").value_counts()
    for val_, n in vc.items():
        pct = 100 * n / len(df)
        rows.append([c, val_, int(n), f"{pct:.1f}%"])
cat_tbl = pd.DataFrame(rows, columns=["variable", "category", "count", "share"])
cat_tbl.to_csv(TABLE_DIR / "03_categorical_distribution.csv", index=False)
md_table(cat_tbl)

# ---------------------------------------------------------------- table 4 — correlations
section("Table 4 — Correlations with log_price (train+val+test)")
corr_cols = ["bedrooms", "bathrooms", "floor_size_sqm", "land_size_sqm",
             "suburb_te", "desc_word_count", "has_gps", "has_floor_size",
             "has_land_size", "is_harare", "is_bulawayo",
             "type_houses", "type_townhouses", "type_flats_apartments",
             "borehole", "swimming_pool", "solar_system", "electric_fence"]
corr_cols = [c for c in corr_cols if c in df.columns]
corrs = df[corr_cols + ["log_price"]].corr()["log_price"].drop("log_price").sort_values(ascending=False)
corr_tbl = corrs.reset_index()
corr_tbl.columns = ["feature", "correlation_with_log_price"]
corr_tbl["abs_corr"] = corr_tbl["correlation_with_log_price"].abs()
corr_tbl = corr_tbl.sort_values("abs_corr", ascending=False).drop("abs_corr", axis=1)
corr_tbl.to_csv(TABLE_DIR / "04_correlations_with_log_price.csv", index=False)
md_table(corr_tbl.round(3))

# ---------------------------------------------------------------- table 5 — missing data
section("Table 5 — Missing data")
miss = df.isna().mean().sort_values(ascending=False)
miss = miss[miss > 0].reset_index()
miss.columns = ["column", "missing_share"]
miss["missing_share"] = (miss["missing_share"] * 100).round(1).astype(str) + "%"
miss.to_csv(TABLE_DIR / "05_missing_data.csv", index=False)
md_table(miss)

# ---------------------------------------------------------------- table 6 — price by category
section("Table 6 — Median price by city and house type")
def price_stats(col):
    g = df.groupby(col)["price_usd"].agg(
        count="count",
        median=lambda s: int(s.median()),
        mean=lambda s: int(s.mean()),
        p25=lambda s: int(s.quantile(.25)),
        p75=lambda s: int(s.quantile(.75)),
    ).reset_index().sort_values("median", ascending=False)
    return g

price_by_city = price_stats("city").head(10)
price_by_type = price_stats("house_type")
combined = pd.concat([
    price_by_city.rename(columns={"city": "category"}).assign(group="city"),
    price_by_type.rename(columns={"house_type": "category"}).assign(group="house_type"),
], ignore_index=True)[["group", "category", "count", "median", "mean", "p25", "p75"]]
combined.to_csv(TABLE_DIR / "06_price_by_city_and_type.csv", index=False)
md_table(combined)

# ---------------------------------------------------------------- write combined markdown
header = [
    "# EDA Tables — HDSC405 House Price Project",
    "",
    f"_Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}_",
    f"_Source: train.csv + val.csv + test.csv (n = {len(df):,})_",
]
MD_OUT.write_text("\n".join(header + md), encoding="utf-8")

print("✅ Tables written:")
for p in sorted(TABLE_DIR.glob("*.csv")):
    print(f"   {p}")
print(f"   {MD_OUT}")