"""
02b_discover_townhouses.py

Step 3b — Add townhouses to the house union so we clear the 2,400 target.

Why
---
Step 3's union of sitemap houses + live houses = 2,174. That's 226 short of
the 2,400 target. Townhouses are residential for-sale dwellings and are a
defensible addition (documented in the report methodology).

Strategy
--------
1. Fetch the sitemap again and extract *townhouse* URLs (/for-sale/townhouses-<id>).
2. Paginate /townhouses-for-sale?page=N to catch any live townhouses missing
   from the sitemap.
3. Union everything:
   sitemap_houses + live_houses + sitemap_townhouses + live_townhouses
4. Write to data/raw/house_urls_all_residential.txt (the scraper's new input).

Outputs
-------
data/raw/house_urls_townhouses_sitemap.txt
data/raw/house_urls_townhouses_live.txt
data/raw/house_urls_all_residential.txt   <-- scraper consumes this
data/raw/step3b_townhouse_log.txt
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
MAX_PAGES = 200
EMPTY_STREAK_STOP = 3

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

ALL_HOUSES_FILE = RAW / "house_urls_all.txt"
TH_SITEMAP_FILE = RAW / "house_urls_townhouses_sitemap.txt"
TH_LIVE_FILE    = RAW / "house_urls_townhouses_live.txt"
FINAL_FILE      = RAW / "house_urls_all_residential.txt"
LOG_FILE        = RAW / "step3b_townhouse_log.txt"


def get(url):
    r = requests.get(url, headers=HEADERS, timeout=30)
    time.sleep(PAUSE)
    return r


# ---------------------------------------------------------- 1. houses union
if not ALL_HOUSES_FILE.exists():
    raise SystemExit(f"Missing {ALL_HOUSES_FILE}. Run 02_discover_live_urls.py first.")
houses = {u.strip() for u in ALL_HOUSES_FILE.read_text(encoding="utf-8").splitlines() if u.strip()}
print(f"Houses union loaded: {len(houses):,}")

# ---------------------------------------------------------- 2. sitemap townhouses
print("\nFetching sitemap for townhouses...")
resp = requests.get(SITEMAP_URL, headers=HEADERS, timeout=60)
resp.raise_for_status()
raw = resp.content
if raw[:2] == b"\x1f\x8b":
    raw = gzip.decompress(raw)
text = raw.decode("utf-8", errors="replace")
th_sitemap = {
    m for m in re.findall(r"https?://[^\s<>\"']+/for-sale/townhouses-[a-z0-9]+", text)
}
print(f"Townhouses in sitemap: {len(th_sitemap):,}")

# ---------------------------------------------------------- 3. live townhouses
print("\nPaginating /townhouses-for-sale...")
log_lines = [
    f"Step 3b townhouse discovery — {datetime.now():%Y-%m-%d %H:%M:%S}",
    f"Houses union: {len(houses):,}",
    f"Townhouses in sitemap: {len(th_sitemap):,}",
    "",
    f"{'page':>5}  {'status':>6}  {'found':>6}  {'new':>6}  {'cum_live':>9}",
    "-" * 45,
]
th_live = set()
page = 1
empty = 0
while page <= MAX_PAGES:
    url = f"{BASE}/townhouses-for-sale?page={page}"
    try:
        r = get(url)
    except Exception:
        time.sleep(3)
        try:
            r = get(url)
        except Exception:
            break
    if r.status_code != 200:
        log_lines.append(f"{page:>5}  {r.status_code:>6}  (non-200, stopping)")
        break
    found = {BASE + m for m in re.findall(r"/for-sale/townhouses-[a-z0-9]+", r.text)}
    new = found - th_live
    th_live |= found
    log_lines.append(f"{page:>5}  {'200':>6}  {len(found):>6}  {len(new):>6}  {len(th_live):>9}")
    if found:
        print(f"  page {page:>3}  found {len(found):>2}  new {len(new):>2}  live {len(th_live):>4}")
        empty = 0
    else:
        empty += 1
        print(f"  page {page:>3}  empty ({empty}/{EMPTY_STREAK_STOP})")
        if empty >= EMPTY_STREAK_STOP:
            break
    page += 1

# ---------------------------------------------------------- 4. union & save
all_th = th_sitemap | th_live
final = houses | all_th

TH_SITEMAP_FILE.write_text("\n".join(sorted(th_sitemap)), encoding="utf-8")
TH_LIVE_FILE.write_text("\n".join(sorted(th_live - th_sitemap)), encoding="utf-8")
FINAL_FILE.write_text("\n".join(sorted(final)), encoding="utf-8")

log_lines += [
    "-" * 45, "",
    f"Townhouses (sitemap)       : {len(th_sitemap):,}",
    f"Townhouses (live found)    : {len(th_live):,}",
    f"Townhouses (new, not sitemap): {len(th_live - th_sitemap):,}",
    f"All townhouses (union)     : {len(all_th):,}",
    f"Houses                     : {len(houses):,}",
    f"FINAL UNION                : {len(final):,}",
    f"Target                     : 2,400",
    f"Hit target                 : {'YES' if len(final) >= 2400 else 'NO'}",
]
LOG_FILE.write_text("\n".join(log_lines), encoding="utf-8")

print(f"\n{'=' * 50}")
print(f"STEP 3b COMPLETE")
print(f"{'=' * 50}")
print(f"  Houses            : {len(houses):,}")
print(f"  Townhouses        : {len(all_th):,}")
print(f"  FINAL UNION       : {len(final):,}   (target 2,400)")
print(f"\nSaved: {FINAL_FILE.name}")