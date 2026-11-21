"""
peek_listing.py — inspect one saved HTML to see how bedroom/bathroom/garage/
lounge information is actually stored in the page.

Usage:
    python src/peek_listing.py data/raw/sample_listings/ACH258241.html
"""
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw/sample_listings/ACH258241.html")
html = path.read_text(encoding="utf-8")
soup = BeautifulSoup(html, "html.parser")

print(f"File: {path}  ({len(html):,} chars)\n")

# ---- 1. Any element whose text mentions garage/lounge/bedroom/bathroom ----
print("=" * 80)
print("All short elements containing garage/lounge/bedroom/bathroom")
print("=" * 80)
for el in soup.find_all(True):
    if el.name in ("script", "style"):
        continue
    t = el.get_text(" ", strip=True)
    if not t or len(t) > 120:
        continue
    if re.search(r"garage|lounge|bedroom|bathroom|parking|carport", t, re.I):
        cls = " ".join(el.get("class", [])) or ""
        eid = el.get("id") or ""
        attrs = {k: v for k, v in el.attrs.items() if k not in ("class", "id")}
        print(f"<{el.name}> class={cls!r} id={eid!r}")
        if attrs:
            print(f"        attrs: {attrs}")
        print(f"        text : {t!r}")
        print()

# ---- 2. All icons/svg with a "title" or alt attribute ----
print("=" * 80)
print("Icons or images with title/alt mentioning rooms")
print("=" * 80)
for el in soup.find_all(["img", "svg", "i", "span"]):
    alt = el.get("alt") or el.get("title") or ""
    if re.search(r"garage|lounge|bedroom|bathroom|parking|car", alt, re.I):
        print(f"<{el.name}> alt/title={alt!r} class={el.get('class')}")

# ---- 3. Any "data-*" attributes that look like counts ----
print("=" * 80)
print("Elements with data-* attributes near garage/lounge/bedroom")
print("=" * 80)
for el in soup.find_all(True):
    for k, v in el.attrs.items():
        if k.startswith("data-") and re.search(r"garage|lounge|bed|bath|park", str(v), re.I):
            print(f"<{el.name}> {k}={v!r}")
        if k.startswith("data-") and re.search(r"garage|lounge|bed|bath|park", k, re.I):
            print(f"<{el.name}> {k}={v!r}")

# ---- 4. Raw text around the FIRST occurrence of 'garage' (window) ----
print("=" * 80)
print("Raw HTML context around first 'garage' (500 chars before/after)")
print("=" * 80)
m = re.search(r"garage", html, re.I)
if m:
    start = max(0, m.start() - 500)
    end   = min(len(html), m.end() + 500)
    print(html[start:end])
else:
    print("  'garage' NOT found anywhere in HTML")

# ---- 5. Same for 'lounge' ----
print()
print("=" * 80)
print("Raw HTML context around first 'lounge' (500 chars before/after)")
print("=" * 80)
m = re.search(r"lounge", html, re.I)
if m:
    start = max(0, m.start() - 500)
    end   = min(len(html), m.end() + 500)
    print(html[start:end])
else:
    print("  'lounge' NOT found anywhere in HTML")