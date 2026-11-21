"""
02c_expand_url_pool.py

Step 3c — Expand the URL pool to give safety margin against cleaning losses.

Starting pool: 2,491 (houses + townhouses from Step 3b).
Adds:
  1. Flats + apartments from sitemap (category: flats-apartments)
  2. Garden flats from sitemap (category: garden-flats)
  3. City-path pagination: /houses-for-sale/{city}?page=N for 10 cities
     (catches houses the national pagination missed)

Final output is the scraper's input file.
"""

import gzip
import re
import time
from datetime import datetime
from pathlib import Path

import requests

BASE = "https://www.property.co.zw"
SITEMAP_URL = f"{BASE}/content/sitemap/advert-en.xml"
HEADERS = {
    "User-Agent": (
        "HDSC405-AcademicScraper/1.0 "
        "(University of Zimbabwe; student R234715K; "
        "contact King.Chingaona@students.uz.ac.zw)"
    )
}
PAUSE = 1.5
MAX_PAGES_PER_CITY = 60
EMPTY_STREAK_STOP = 3
CITIES = [
    "harare", "bulawayo", "mutare", "gweru", "masvingo",
    "chitungwiza", "kwekwe", "kadoma", "marondera", "bindura",
]

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

START_FILE   = RAW / "house_urls_all_residential.txt"   # 2,491 from Step 3b
FLATS_FILE   = RAW / "house_urls_flats.txt"
CITY_FILE    = RAW / "house_urls_citypath.txt"
FINAL_FILE   = RAW / "house_urls_all_expanded.txt"
LOG_FILE     = RAW / "step3c_expansion_log.txt"


def get(url):
    r = requests.get(url, headers=HEADERS, timeout=30)
    time.sleep(PAUSE)
    return r


# ---------------------------------------------------------- load starting pool
if not START_FILE.exists():
    raise SystemExit(f"Missing {START_FILE}. Run 02b_discover_townhouses.py first.")
current = {u.strip() for u in START_FILE.read_text(encoding="utf-8").splitlines() if u.strip()}
print(f"Starting pool (Step 3b): {len(current):,}\n")

# ---------------------------------------------------------- fetch sitemap once
print("Fetching sitemap for flats...")
resp = requests.get(SITEMAP_URL, headers=HEADERS, timeout=60)
resp.raise_for_status()
raw = resp.content
if raw[:2] == b"\x1f\x8b":
    raw = gzip.decompress(raw)
text = raw.decode("utf-8", errors="replace")

flats_apts = {m for m in re.findall(
    r"https?://[^\s<>\"']+/for-sale/flats-apartments-[a-z0-9]+", text)}
garden_flats = {m for m in re.findall(
    r"https?://[^\s<>\"']+/for-sale/garden-flats-[a-z0-9]+", text)}
flats_all = flats_apts | garden_flats
print(f"  flats-apartments : {len(flats_apts):,}")
print(f"  garden-flats     : {len(garden_flats):,}")
print(f"  flats total      : {len(flats_all):,}")
print(f"  NEW (not in pool): {len(flats_all - current):,}\n")

# ---------------------------------------------------------- city-path pagination
print("Paginating city paths (/houses-for-sale/{city}?page=N)...")
city_hits = {}
city_new_total = set()
log_lines = [
    f"Step 3c expansion log — {datetime.now():%Y-%m-%d %H:%M:%S}",
    f"Starting pool: {len(current):,}",
    f"Flats found: {len(flats_all):,} (new: {len(flats_all - current):,})",
    "",
    f"{'city':>14}  {'pages':>6}  {'found':>6}  {'new':>6}",
    "-" * 40,
]

for city in CITIES:
    city_urls = set()
    empty = 0
    pages = 0
    for page in range(1, MAX_PAGES_PER_CITY + 1):
        url = (f"{BASE}/houses-for-sale/{city}" if page == 1
               else f"{BASE}/houses-for-sale/{city}?page={page}")
        try:
            r = get(url)
        except Exception:
            time.sleep(3)
            try:
                r = get(url)
            except Exception:
                break
        if r.status_code != 200:
            break
        found = {BASE + m for m in re.findall(r"/for-sale/houses-[a-z0-9]+", r.text)}
        new = found - city_urls
        city_urls |= found
        pages = page
        if found:
            empty = 0
        else:
            empty += 1
            if empty >= EMPTY_STREAK_STOP:
                break
    extra = city_urls - current - flats_all
    city_new_total |= extra
    city_hits[city] = {"pages": pages, "found": len(city_urls), "new": len(extra)}
    line = f"{city:>14}  {pages:>6}  {len(city_urls):>6}  {len(extra):>6}"
    print(f"  {line}")
    log_lines.append(line)

# ---------------------------------------------------------- save
flats_new = flats_all - current
final = current | flats_all | city_new_total

FLATS_FILE.write_text("\n".join(sorted(flats_all)), encoding="utf-8")
CITY_FILE.write_text("\n".join(sorted(city_new_total)), encoding="utf-8")
FINAL_FILE.write_text("\n".join(sorted(final)), encoding="utf-8")

log_lines += [
    "-" * 40, "",
    f"Starting pool      : {len(current):,}",
    f"Flats (total)      : {len(flats_all):,}",
    f"Flats (new)        : {len(flats_new):,}",
    f"City-path (new)    : {len(city_new_total):,}",
    f"FINAL UNION        : {len(final):,}",
    f"Target (raw)       : 3,000+ recommended",
    f"Margin vs 2,400    : +{len(final) - 2400:,}",
]
LOG_FILE.write_text("\n".join(log_lines), encoding="utf-8")

print(f"\n{'=' * 50}")
print(f"STEP 3c COMPLETE")
print(f"{'=' * 50}")
print(f"  Starting pool  : {len(current):,}")
print(f"  + Flats        : +{len(flats_new):,}")
print(f"  + City-path    : +{len(city_new_total):,}")
print(f"  FINAL UNION    : {len(final):,}")
print(f"\nSaved: {FINAL_FILE.name}")