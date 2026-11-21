"""Quick inspection of data/processed/listings.csv for pilot verification."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "processed" / "listings.csv"
IMG = ROOT / "images"

if not CSV.exists():
    raise SystemExit(f"CSV not found: {CSV}\nRun 04_scraper.py first.")

rows = list(csv.DictReader(CSV.open(encoding="utf-8")))
print(f"CSV: {CSV}")
print(f"Rows: {len(rows)}\n")

print("=" * 100)
print("FIRST 3 ROWS — key columns")
print("=" * 100)
for r in rows[:3]:
    photos = r["photo_files"].split("|") if r["photo_files"] else []
    print(f"listing_id = {r['listing_id']}")
    print(f"  price_usd      = {r['price_usd']!r}")
    print(f"  bedrooms       = {r['bedrooms']!r}")
    print(f"  bathrooms      = {r['bathrooms']!r}")
    print(f"  garages        = {r['garages']!r}")
    print(f"  lounges        = {r['lounges']!r}")
    print(f"  suburb         = {r['suburb']!r}")
    print(f"  city           = {r['city']!r}")
    print(f"  lat/lon        = {r['latitude']!r} / {r['longitude']!r}")
    print(f"  land_size_sqm  = {r['land_size_sqm']!r}")
    print(f"  floor_size_sqm = {r['floor_size_sqm']!r}")
    print(f"  n_photos_found = {r['n_photos_found']!r}  (saved: {len(photos)})")
    print()

print("=" * 100)
print("COLUMN FILL RATES (non-empty / total)")
print("=" * 100)
cols = ["price_usd","bedrooms","bathrooms","garages","lounges",
        "floor_size_sqm","land_size_sqm","suburb","city",
        "latitude","longitude",
        "description","agency_name","photo_files","date_posted"]
for c in cols:
    filled = sum(1 for r in rows if r.get(c) not in (None, "", "None"))
    pct = 100 * filled / len(rows) if rows else 0
    print(f"  {c:18s} {filled:>4}/{len(rows):<4}  ({pct:5.1f}%)")
print()

print("=" * 100)
print("IMAGES")
print("=" * 100)
if IMG.exists():
    imgs = list(IMG.glob("*.jpg"))
    webps = list(IMG.glob("*.webp"))
    print(f"  jpg files : {len(imgs)}")
    print(f"  webp files: {len(webps)}")
    if imgs:
        sizes = [p.stat().st_size for p in imgs]
        print(f"  smallest jpg: {min(sizes):,} bytes  ({imgs[0].name})")
        print(f"  largest jpg : {max(sizes):,} bytes")
        print(f"  mean jpg    : {sum(sizes)//len(sizes):,} bytes")