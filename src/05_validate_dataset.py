"""
05_validate_dataset.py

Step 6 — Validate the scraped dataset and produce a cleaning report.

Run AFTER the full scrape (`04_scraper.py`) has finished.

Outputs
-------
data/processed/listings_clean.csv          — cleaned dataset for modelling
data/processed/data_dictionary.md          — Markdown data dictionary
data/processed/validation_report.txt       — human-readable cleaning log
data/processed/outliers_flagged.csv        — rows flagged as price outliers
"""

import csv
from collections import Counter
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------- config
ROOT = Path(__file__).resolve().parent.parent
IN_FILE       = ROOT / "data" / "processed" / "listings.csv"
CLEAN_FILE    = ROOT / "data" / "processed" / "listings_clean.csv"
DICT_FILE     = ROOT / "data" / "processed" / "data_dictionary.md"
REPORT_FILE   = ROOT / "data" / "processed" / "validation_report.txt"
OUTLIER_FILE  = ROOT / "data" / "processed" / "outliers_flagged.csv"
IMG_DIR       = ROOT / "images"

# Plausibility bounds for cleaning (very conservative — only remove obvious junk)
PRICE_MIN_USD    = 2000        # below this is a deposit / typo
PRICE_MAX_USD    = 5_000_000   # above this is likely commercial mislabel
BEDROOMS_MIN     = 0
BEDROOMS_MAX     = 20
BATHROOMS_MIN    = 0
BATHROOMS_MAX    = 20
FLOOR_MIN_SQM    = 10
FLOOR_MAX_SQM    = 5000
LAND_MIN_SQM     = 20
LAND_MAX_SQM     = 200_000
MIN_PHOTOS_OK    = 1           # at least one photo for the CNN pipeline

# Columns that must be present for a row to enter the model dataset
REQUIRED_FOR_MODEL = ["price_usd", "bedrooms", "suburb", "city", "description"]

# Columns we keep even if sparse — documented as "raw only, excluded from model"
SPARSE_BUT_KEPT = ["garages", "lounges", "land_size_sqm"]


# ---------------------------------------------------------------- helpers
def coerce_numeric(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def section(title, lines):
    lines.append("")
    lines.append("=" * 78)
    lines.append(title)
    lines.append("=" * 78)


def main():
    if not IN_FILE.exists():
        raise SystemExit(f"Missing {IN_FILE}. Run 04_scraper.py first.")

    print(f"Loading {IN_FILE}...")
    df = pd.read_csv(IN_FILE, dtype=str)   # read all as str, coerce below
    n0 = len(df)
    log = [f"Input file      : {IN_FILE.name}",
           f"Rows on disk    : {n0:,}"]

    # ---- 1. dedupe by listing_id
    section("1. DEDUPLICATION", log)
    n_before = len(df)
    df = df.drop_duplicates(subset=["listing_id"], keep="first")
    log.append(f"  removed duplicate listing_ids: {n_before - len(df):,}")
    log.append(f"  rows remaining             : {len(df):,}")

    # ---- 2. coerce numerics
    section("2. NUMERIC COERCION", log)
    numeric_cols = ["price_usd", "bedrooms", "bathrooms", "garages", "lounges",
                    "floor_size_sqm", "land_size_sqm",
                    "latitude", "longitude", "n_photos_found"]
    df = coerce_numeric(df, numeric_cols)
    log.append(f"  coerced {len(numeric_cols)} columns to numeric")

    # ---- 3. required fields
    section("3. REQUIRED FIELDS (must be present for modelling)", log)
    for c in REQUIRED_FOR_MODEL:
        if c in df.columns:
            before = len(df)
            df = df[df[c].notna() & (df[c].astype(str).str.strip() != "")]
            log.append(f"  {c:18s} present in {len(df):,}/{before:,}  "
                       f"(-{before - len(df):,})")

    # ---- 4. price bounds
    section("4. PRICE PLAUSIBILITY", log)
    n_before = len(df)
    df = df[(df["price_usd"] >= PRICE_MIN_USD) & (df["price_usd"] <= PRICE_MAX_USD)]
    log.append(f"  kept price range ${PRICE_MIN_USD:,}–${PRICE_MAX_USD:,}: "
               f"{len(df):,}  (-{n_before - len(df):,})")

    # ---- 5. bedrooms / bathrooms bounds
    section("5. BEDROOM / BATHROOM BOUNDS", log)
    for col, lo, hi in [("bedrooms", BEDROOMS_MIN, BEDROOMS_MAX),
                        ("bathrooms", BATHROOMS_MIN, BATHROOMS_MAX)]:
        if col in df.columns:
            n_before = len(df)
            df = df[df[col].isna() | ((df[col] >= lo) & (df[col] <= hi))]
            log.append(f"  {col:12s} kept [{lo},{hi}] or missing: "
                       f"{len(df):,}  (-{n_before - len(df):,})")

    # ---- 6. floor / land bounds (do not delete rows — set implausible to NaN)
    section("6. FLOOR / LAND SIZE SANITY (values set to NaN, rows kept)", log)
    if "floor_size_sqm" in df.columns:
        bad = (df["floor_size_sqm"] < FLOOR_MIN_SQM) | (df["floor_size_sqm"] > FLOOR_MAX_SQM)
        n_bad = bad.sum()
        df.loc[bad, "floor_size_sqm"] = pd.NA
        log.append(f"  floor_size_sqm implausible: {n_bad:,} set to NaN")
    if "land_size_sqm" in df.columns:
        bad = (df["land_size_sqm"] < LAND_MIN_SQM) | (df["land_size_sqm"] > LAND_MAX_SQM)
        n_bad = bad.sum()
        df.loc[bad, "land_size_sqm"] = pd.NA
        log.append(f"  land_size_sqm implausible : {n_bad:,} set to NaN")

    # ---- 7. flag extreme price outliers (do not delete — flag for review)
    section("7. PRICE OUTLIERS (flagged, not removed)", log)
    q1, q3 = df["price_usd"].quantile([0.01, 0.99])
    log.append(f"  1st percentile price: ${q1:,.0f}")
    log.append(f"  99th percentile     : ${q3:,.0f}")
    outliers = df[(df["price_usd"] < q1) | (df["price_usd"] > q3)]
    outliers.to_csv(OUTLIER_FILE, index=False)
    log.append(f"  flagged {len(outliers):,} rows → {OUTLIER_FILE.name}")
    log.append(f"  (flagged rows REMAIN in listings_clean.csv — the notebook decides)")

    # ---- 8. column fill rates on the cleaned dataset
    section("8. COLUMN FILL RATES (cleaned dataset)", log)
    for c in df.columns:
        if c in ("listing_id",):
            continue
        filled = df[c].notna().sum()
        pct = 100 * filled / len(df) if len(df) else 0
        log.append(f"  {c:22s} {filled:>5,}/{len(df):<5,}  ({pct:5.1f}%)")

    # ---- 9. descriptive stats
    section("9. NUMERIC DESCRIPTIVES", log)
    desc_cols = [c for c in ["price_usd","bedrooms","bathrooms","floor_size_sqm",
                             "land_size_sqm","latitude","longitude"]
                 if c in df.columns]
    for c in desc_cols:
        s = df[c].dropna()
        if len(s):
            log.append(f"  {c:18s} n={len(s):>5,}  min={s.min():>10.1f}  "
                       f"median={s.median():>10.1f}  max={s.max():>12.1f}")

    # ---- 10. categorical distributions
    section("10. TOP CATEGORIES", log)
    for c in ["city", "house_type"]:
        if c in df.columns:
            log.append(f"\n  {c}:")
            for val, n in df[c].fillna("(missing)").value_counts().head(10).items():
                log.append(f"    {val:35s} {n:>5,}")

    # ---- 11. photo coverage
    section("11. PHOTO COVERAGE", log)
    if IMG_DIR.exists():
        jpgs = list(IMG_DIR.glob("*.jpg"))
        ids_with_photos = {p.stem.rsplit("_", 1)[0] for p in jpgs}
        log.append(f"  total JPEG files         : {len(jpgs):,}")
        log.append(f"  listing_ids with ≥1 photo: {len(ids_with_photos):,}")
        log.append(f"  listings in dataset      : {len(df):,}")
        missing = len(df) - len(df["listing_id"].isin(ids_with_photos))
        log.append(f"  listings with 0 photos   : {max(0, missing):,}")

    # ---- 12. sparse columns report (for the report limitations)
    section("12. SPARSE COLUMNS (excluded from model features)", log)
    for c in SPARSE_BUT_KEPT:
        if c in df.columns:
            fill = df[c].notna().sum()
            pct = 100 * fill / len(df) if len(df) else 0
            log.append(f"  {c:18s} {fill:>5,}/{len(df):<5,}  ({pct:5.1f}%)  "
                       f"— raw only, excluded from model")

    # ---- write outputs
    df.to_csv(CLEAN_FILE, index=False)

    log.insert(0, f"FINAL ROWS IN CLEAN DATASET: {len(df):,}")
    log.insert(0, "")
    log.insert(0, "=" * 78)
    log.insert(0, "DATASET VALIDATION REPORT — HDSC405 House Price Project")
    log.insert(0, "=" * 78)

    # ---- data dictionary (Markdown)
    dictionary = """# Data Dictionary — listings_clean.csv

| Column | Type | Description |
|---|---|---|
| listing_id | str | Unique ID (from URL slug, uppercased) |
| url | str | Source listing URL on property.co.zw |
| scrape_date | date | Date scraped (YYYY-MM-DD) |
| scrape_time | time | Time scraped (HH:MM:SS) |
| date_posted | date | Listing posted date (JSON-LD `datePosted`) |
| price_usd | float | Asking price in USD (JSON-LD `offers.price`) |
| price_currency_raw | str | Raw currency code from listing (retained for audit) |
| title | str | Listing headline (`<h1>`) |
| house_type | str | houses / townhouses / flats-apartments / garden-flats |
| bedrooms | int | Number of bedrooms (JSON-LD `numberOfBedrooms`) |
| bathrooms | int | Number of bathrooms (JSON-LD `numberOfBathroomsTotal`) |
| garages | int | Garage count, extracted from description (sparse ~10–15%) |
| lounges | int | Lounge count, extracted from description (sparse ~10–15%) |
| floor_size_sqm | float | Floor size (JSON-LD `floorSize`) |
| land_size_sqm | float | Land size, extracted from description (sparse ~10%) |
| city | str | Main city (from JSON-LD `addressRegion` mapped to canonical name) |
| suburb | str | Suburb (from JSON-LD `addressLocality`) |
| area | str | Wider area (from JSON-LD `addressRegion`) |
| latitude | float | GPS latitude (JSON-LD `geo`, ~50% coverage) |
| longitude | float | GPS longitude (JSON-LD `geo`, ~50% coverage) |
| description | str | Full description text (JSON-LD `description`) |
| agency_name | str | Listing agency name |
| agency_slug | str | Agency slug (for URL join) |
| n_photos_found | int | Number of photos in JSON-LD (may be > saved) |
| photo_files | str | Pipe-separated saved filenames in `images/` |
| borehole | 0/1 | Amenity flag from description text |
| swimming_pool | 0/1 | Amenity flag |
| solar_system | 0/1 | Amenity flag |
| generator | 0/1 | Amenity flag |
| electric_fence | 0/1 | Amenity flag |
| cctv | 0/1 | Amenity flag |
| alarm_system | 0/1 | Amenity flag |
| automated_gate | 0/1 | Amenity flag |
| cottage | 0/1 | Amenity flag |
| gazebo | 0/1 | Amenity flag |
| tennis_court | 0/1 | Amenity flag |
| study_room | 0/1 | Amenity flag |
| dining_room | 0/1 | Amenity flag |
| family_room | 0/1 | Amenity flag |
| walk_in_closet | 0/1 | Amenity flag |
| corner_stand | 0/1 | Amenity flag |
| gym | 0/1 | Amenity flag |
| solar_geyser | 0/1 | Amenity flag |
| smart_home | 0/1 | Amenity flag |

## Notes

- **Sparse columns** (`garages`, `lounges`, `land_size_sqm`) are retained in
  the raw dataset for completeness but should be **excluded from model
  features** because of high missingness (see limitations in the report).
- **Images** live in `images/`; filenames match `listing_id` + `_N.jpg`,
  matching the `photo_files` column.
- **Currency** was already filtered to USD during scraping; `price_currency_raw`
  is retained for audit only.
- **Outliers** flagged in `outliers_flagged.csv` are **not** removed from the
  cleaned dataset — the modelling notebook decides whether to trim them.
"""
    DICT_FILE.write_text(dictionary, encoding="utf-8")

    REPORT_FILE.write_text("\n".join(log), encoding="utf-8")

    # ---- print summary
    print("\n".join(log[-40:]))      # last 40 lines on screen
    print()
    print("=" * 60)
    print(f"CLEAN DATASET        : {CLEAN_FILE}")
    print(f"DATA DICTIONARY      : {DICT_FILE}")
    print(f"FULL REPORT          : {REPORT_FILE}")
    print(f"OUTLIERS (flagged)   : {OUTLIER_FILE}")
    print("=" * 60)


if __name__ == "__main__":
    main()