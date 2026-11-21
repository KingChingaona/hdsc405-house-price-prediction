"""
02_discover_live_urls.py

Step 3 — Discover live house-for-sale URLs via pagination and union them with
the sitemap baseline from Step 2.

Why
---
Step 2 showed the sitemap contains 1,771 houses — short of the required 2,400.
The live search page reports more active houses than the sitemap contains, so we
paginate /houses-for-sale?page=N to capture the missing URLs.

Outputs
-------
data/raw/house_urls_live.txt         — houses found live but NOT in sitemap
data/raw/house_urls_all.txt          — union (sitemap + live), the scraper's input
data/raw/step3_discovery_log.txt     — page-by-page record

Ethics
------
- Same UA as Step 2 (identifies project, purpose, student reg. no., contact).
- PAUSE = 1.5 s between requests.
- Only public, robots-allowed path: /houses-for-sale?page=N.
- Stop rule: three consecutive empty pages.
"""

import re
import time
from datetime import datetime
from pathlib import Path

import requests

# ---------------------------------------------------------------- constants
BASE = "https://www.property.co.zw"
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
TARGET = 2400

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

SITEMAP_FILE = RAW_DIR / "house_urls_sitemap.txt"
LIVE_FILE    = RAW_DIR / "house_urls_live.txt"
ALL_FILE     = RAW_DIR / "house_urls_all.txt"
LOG_FILE     = RAW_DIR / "step3_discovery_log.txt"


def get(url):
    r = requests.get(url, headers=HEADERS, timeout=30)
    time.sleep(PAUSE)
    return r


# ---------------------------------------------------------------- load sitemap
if not SITEMAP_FILE.exists():
    raise SystemExit(
        f"Sitemap baseline not found at {SITEMAP_FILE}. "
        "Run 01_sitemap_audit.py first."
    )
sitemap_urls = {u.strip() for u in SITEMAP_FILE.read_text(encoding="utf-8").splitlines() if u.strip()}
print(f"Sitemap baseline loaded: {len(sitemap_urls):,} houses\n")

# ---------------------------------------------------------------- paginate
log_lines = [
    f"Step 3 discovery log — {datetime.now():%Y-%m-%d %H:%M:%S}",
    f"Sitemap baseline: {len(sitemap_urls):,} houses",
    f"Target union: {TARGET:,}",
    "",
    f"{'page':>5}  {'status':>6}  {'found':>6}  {'new':>6}  {'cum_live':>9}  {'union':>7}",
    "-" * 55,
]

live_urls = set()
page = 1
empty_streak = 0

while page <= MAX_PAGES:
    url = f"{BASE}/houses-for-sale?page={page}"
    try:
        r = get(url)
    except Exception as e:
        print(f"  page {page:>3}  network error ({type(e).__name__}) — retrying once")
        time.sleep(3)
        try:
            r = get(url)
        except Exception as e2:
            print(f"  page {page:>3}  retry failed ({type(e2).__name__}) — stopping")
            break

    if r.status_code != 200:
        line = f"{page:>5}  {r.status_code:>6}  {'':>6}  {'':>6}  {'':>9}  {'':>7}"
        print(f"  page {page:>3}  HTTP {r.status_code} — stopping")
        log_lines.append(line + "  <- non-200, stopping")
        break

    # Extract house-listing URLs from this page
    found = {BASE + m for m in re.findall(r"/for-sale/houses-[a-z0-9]+", r.text)}
    new   = found - live_urls
    live_urls |= found
    union = sitemap_urls | live_urls

    line = (f"{page:>5}  {'200':>6}  {len(found):>6}  {len(new):>6}  "
            f"{len(live_urls):>9}  {len(union):>7}")
    log_lines.append(line)

    if found:
        print(f"  page {page:>3}  found {len(found):>2}  new {len(new):>2}  "
              f"live {len(live_urls):>5}  union {len(union):>5}")
        empty_streak = 0
    else:
        empty_streak += 1
        print(f"  page {page:>3}  empty ({empty_streak}/{EMPTY_STREAK_STOP})")
        if empty_streak >= EMPTY_STREAK_STOP:
            print(f"  three empty pages in a row — stopping")
            break

    if len(union) >= TARGET:
        print(f"\n  Union reached target ({len(union):,} >= {TARGET:,}).")
        # keep going a little to capture more (max 3 extra pages), then stop
        if len(union) >= TARGET + 50:
            print("  Stopping cleanly.")
            break

    page += 1

# ---------------------------------------------------------------- save
new_only = live_urls - sitemap_urls
union = sitemap_urls | live_urls

LIVE_FILE.write_text("\n".join(sorted(new_only)), encoding="utf-8")
ALL_FILE.write_text("\n".join(sorted(union)), encoding="utf-8")

log_lines += [
    "-" * 55,
    "",
    f"Pages crawled      : {page}",
    f"Live URLs found    : {len(live_urls):,}",
    f"  already in sitemap: {len(live_urls & sitemap_urls):,}",
    f"  new (not in sitemap): {len(new_only):,}",
    f"Sitemap baseline   : {len(sitemap_urls):,}",
    f"UNION (all houses) : {len(union):,}",
    f"Target             : {TARGET:,}",
    f"Hit target         : {'YES' if len(union) >= TARGET else 'NO'}",
]
LOG_FILE.write_text("\n".join(log_lines), encoding="utf-8")

print(f"\n{'=' * 55}")
print(f"DISCOVERY COMPLETE")
print(f"{'=' * 55}")
print(f"  Sitemap baseline     : {len(sitemap_urls):,}")
print(f"  Live URLs found      : {len(live_urls):,}")
print(f"  New (not in sitemap) : {len(new_only):,}")
print(f"  UNION (all houses)   : {len(union):,}   (target {TARGET:,})")
print(f"\nSaved:")
print(f"  {LIVE_FILE}")
print(f"  {ALL_FILE}")
print(f"  {LOG_FILE}")