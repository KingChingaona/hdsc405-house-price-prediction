"""
01_sitemap_audit.py

Step 2 — Re-fetch the property.co.zw sitemap into the clean project layout.

Purpose
-------
Establish a reproducible baseline of house-for-sale listings available from the
public sitemap, BEFORE live pagination is added in later steps. This tells us
how many of the 2,400 required houses we can get from the sitemap alone and how
many must come from discovery (Step 3 onward).

Outputs
-------
data/raw/house_urls_sitemap.txt  — one house-for-sale URL per line
data/raw/sitemap_audit.txt       — human-readable audit of the counts

Ethics
------
- Identifies the project, purpose, student reg. no. and contact email in the UA.
- Single request (the sitemap is a public file explicitly meant for crawlers).
"""

import gzip
import re
from collections import Counter
from pathlib import Path

import requests

# ---------------------------------------------------------------- constants
SITEMAP_URL = "https://www.property.co.zw/content/sitemap/advert-en.xml"
HEADERS = {
    "User-Agent": (
        "HDSC405-AcademicScraper/1.0 "
        "(University of Zimbabwe; student R234715K; "
        "contact King.Chingaona@students.uz.ac.zw)"
    )
}

ROOT = Path(__file__).resolve().parent.parent          # ...\house-price-project
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

HOUSES_FILE = RAW_DIR / "house_urls_sitemap.txt"
AUDIT_FILE = RAW_DIR / "sitemap_audit.txt"

# ---------------------------------------------------------------- fetch
print("Fetching sitemap...")
resp = requests.get(SITEMAP_URL, headers=HEADERS, timeout=60)
resp.raise_for_status()
raw = resp.content

# transparently handle gzip (server currently returns Content-Encoding: gzip)
if raw[:2] == b"\x1f\x8b":
    raw = gzip.decompress(raw)

text = raw.decode("utf-8", errors="replace")
print(f"  HTTP status     : {resp.status_code}")
print(f"  Content-Type    : {resp.headers.get('Content-Type')}")
print(f"  Content-Encoding: {resp.headers.get('Content-Encoding')}")
print(f"  Decoded length  : {len(text):,} chars")

# ---------------------------------------------------------------- extract URLs
urls = re.findall(r"https?://[^\s<>\"']+", text)
urls = list(dict.fromkeys(urls))          # dedupe, preserve order
print(f"  Total unique URLs in sitemap: {len(urls):,}")

# ---------------------------------------------------------------- classify
# House listings look like:  https://www.property.co.zw/for-sale/houses-<id>
# Other categories look like: .../for-sale/townhouses-<id>, .../land-<id>, etc.
pattern = re.compile(r"/for-sale/([a-z\-]+?)-[a-z]{3}\d+$")
categories = Counter()
houses = []

for u in urls:
    if "/for-sale/" not in u:
        continue
    m = pattern.search(u)
    if m:
        cat = m.group(1)
        categories[cat] += 1
        if cat == "houses":
            houses.append(u)

# ---------------------------------------------------------------- report
print("\n--- Category breakdown (for-sale only) ---")
for cat, n in categories.most_common():
    print(f"  {cat:35s} {n:,}")

print(f"\n>>> HOUSES for sale in sitemap: {len(houses):,}")

# ---------------------------------------------------------------- write files
HOUSES_FILE.write_text("\n".join(houses), encoding="utf-8")

audit_lines = [
    "Sitemap audit — property.co.zw",
    f"Sitemap URL : {SITEMAP_URL}",
    f"HTTP status : {resp.status_code}",
    f"Total unique URLs : {len(urls):,}",
    "",
    "Category breakdown (for-sale only):",
]
for cat, n in categories.most_common():
    audit_lines.append(f"  {cat:35s} {n:,}")
audit_lines += [
    "",
    f"HOUSES for sale (sitemap baseline): {len(houses):,}",
    "",
    "Interpretation:",
    "  - These are the house-for-sale URLs listed in the public sitemap.",
    "  - The live search page reports ~2,628 active house listings, so a",
    "    portion of live stock is NOT in this sitemap. Step 3 (live pagination)",
    "    will union the sitemap list with freshly-discovered URLs to reach the",
    "    2,400-house target.",
]
AUDIT_FILE.write_text("\n".join(audit_lines), encoding="utf-8")

print(f">>> Saved house URLs to : {HOUSES_FILE}")
print(f">>> Saved audit to      : {AUDIT_FILE}")
print("\n--- First 3 sample house URLs ---")
for u in houses[:3]:
    print(f"  {u}")