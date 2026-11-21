"""
03_inspect_detail_page.py

Step 4 — Fetch ONE property.co.zw listing and diagnose its HTML structure so
that 05_scraper.py can be written with the correct selectors.

Outputs
-------
data/raw/sample_listing.html    — raw HTML (for manual inspection if needed)
data/raw/step4_diagnostic.txt   — human-readable diagnostics
console output                  — what fields were detected and their values
"""

import json
import re
import time
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "HDSC405-AcademicScraper/1.0 "
        "(University of Zimbabwe; student R234715K; "
        "contact King.Chingaona@students.uz.ac.zw)"
    )
}

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

URL_FILE     = RAW / "house_urls_all_residential.txt"
HTML_FILE    = RAW / "sample_listing.html"
DIAG_FILE    = RAW / "step4_diagnostic.txt"


def get_jsonld(soup):
    """Return list of parsed JSON-LD blocks."""
    out = []
    for s in soup.find_all("script", {"type": "application/ld+json"}):
        try:
            data = json.loads(s.string or "")
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            d = stack.pop()
            if isinstance(d, dict):
                out.append(d)
                for v in d.values():
                    if isinstance(v, (dict, list)):
                        stack.append(v)
            elif isinstance(d, list):
                stack.extend(d)
    return out


def first_match(patterns, text, flags=re.I):
    """Return first regex match group(0) from any pattern."""
    for p in patterns:
        m = re.search(p, text, flags)
        if m:
            return m.group(0).strip()
    return None


# ------------------------------------------------------------ pick one URL
if not URL_FILE.exists():
    raise SystemExit(f"Missing {URL_FILE}. Run Step 3b first.")
urls = [u.strip() for u in URL_FILE.read_text(encoding="utf-8").splitlines() if u.strip()]
sample_url = urls[0]
print(f"Inspecting URL : {sample_url}")
print(f"({len(urls):,} URLs in pool)\n")

# ------------------------------------------------------------ fetch
r = requests.get(sample_url, headers=HEADERS, timeout=30)
time.sleep(1.5)
print(f"HTTP status   : {r.status_code}")
print(f"Response size : {len(r.text):,} chars")
if r.status_code != 200:
    raise SystemExit("Failed to fetch the sample page.")

HTML_FILE.write_text(r.text, encoding="utf-8")
print(f"Raw HTML saved to: {HTML_FILE}\n")

soup = BeautifulSoup(r.text, "html.parser")

# ------------------------------------------------------------ diagnostics
diag = []
diag.append(f"Sample URL: {sample_url}")
diag.append(f"Fetched at: {datetime.now():%Y-%m-%d %H:%M:%S}")
diag.append(f"Response size: {len(r.text):,} chars")
diag.append("=" * 70)

# --- 1. page identity ---
diag.append("\n[1] PAGE IDENTITY")
title_tag = soup.find("title")
diag.append(f"  <title>    : {title_tag.get_text(strip=True) if title_tag else 'NOT FOUND'}")
h1s = soup.find_all("h1")
for i, h in enumerate(h1s[:3], 1):
    diag.append(f"  <h1> #{i}   : {h.get_text(' ', strip=True)[:160]}")

# --- 2. JSON-LD? ---
diag.append("\n[2] JSON-LD STRUCTURED DATA")
jsonld_blocks = soup.find_all("script", {"type": "application/ld+json"})
diag.append(f"  blocks found: {len(jsonld_blocks)}")
ld = get_jsonld(soup)
if ld:
    # summarise field presence across all parsed objects
    keys = sorted({k for d in ld for k in d.keys()})
    diag.append(f"  parsed objects: {len(ld)}")
    diag.append(f"  top-level keys: {keys}")

# --- 3. price ---
diag.append("\n[3] PRICE candidates")
text_for_price = soup.get_text(" ", strip=True)[:6000]
price_hits = []
for pat in [
    r"USD\s*[\d,\.]+",
    r"US\$\s*[\d,\.]+",
    r"\$\s*[\d,\.]+",
    r"Price\s*[:\-]?\s*[\d,\.]+",
]:
    m = re.search(pat, text_for_price, re.I)
    if m:
        price_hits.append(m.group(0))
for p in price_hits[:5]:
    diag.append(f"  match: {p}")

# --- 4. bedrooms / bathrooms / garages ---
diag.append("\n[4] ROOM COUNTS candidates")
for label, pat in [
    ("bedrooms", r"\d+\s*(?:bedroom|bed\b)"),
    ("bathrooms", r"\d+\s*(?:bathroom|bath\b)"),
    ("garages", r"\d+\s*(?:garage|gar\b|carport|parking)"),
    ("lounges", r"\d+\s*(?:lounge|living)"),
]:
    m = re.search(pat, text_for_price, re.I)
    diag.append(f"  {label:10s}: {m.group(0) if m else 'NOT FOUND'}")

# --- 5. land / floor size ---
diag.append("\n[5] SIZE candidates")
for label, pat in [
    ("sqm",   r"[\d,\.]+\s*(?:sqm|m²|m2|sq\.?\s*m\b|square met)"),
    ("acres", r"[\d,\.]+\s*(?:acres?|ac\b)"),
    ("ha",    r"[\d,\.]+\s*(?:ha\b|hectares?)"),
]:
    m = re.search(pat, text_for_price, re.I)
    diag.append(f"  {label:6s}: {m.group(0) if m else 'NOT FOUND'}")

# --- 6. description ---
diag.append("\n[6] DESCRIPTION candidates")
# JSON-LD description
if ld:
    for d in ld:
        if isinstance(d.get("description"), str) and len(d["description"]) > 60:
            diag.append(f"  JSON-LD description ({len(d['description'])} chars):")
            diag.append(f"    {d['description'][:180]!r}...")
            break
# class/id contains "description"
desc_classes = []
for el in soup.find_all(["div", "section", "article"]):
    cls = " ".join(el.get("class", [])).lower()
    eid = (el.get("id") or "").lower()
    if "description" in cls or "description" in eid:
        t = el.get_text(" ", strip=True)
        if len(t) > 80:
            desc_classes.append({
                "tag": el.name,
                "class": " ".join(el.get("class", [])) or None,
                "id": el.get("id"),
                "len": len(t),
                "preview": t[:150],
            })
if not desc_classes:
    diag.append("  no class/id containing 'description' with >80 chars")
for d in desc_classes[:3]:
    diag.append(f"  <{d['tag']}> class={d['class']!r} id={d['id']!r} ({d['len']} chars)")
    diag.append(f"    {d['preview']!r}...")

# --- 7. images ---
diag.append("\n[7] IMAGE candidates")
og_images = [m["content"] for m in soup.find_all("meta", property="og:image") if m.get("content")]
diag.append(f"  og:image meta tags: {len(og_images)}")
for u in og_images[:3]:
    diag.append(f"    {u}")

# JSON-LD images
if ld:
    for d in ld:
        im = d.get("image")
        if im:
            ims = im if isinstance(im, list) else [im]
            diag.append(f"  JSON-LD image entries: {len(ims)}")
            for u in ims[:3]:
                if isinstance(u, dict):
                    u = u.get("url")
                if u:
                    diag.append(f"    {u}")
            break

# img tags in gallery-like containers
gallery_imgs = []
for sel in ["[class*=gallery]", "[class*=slider]", "[class*=carousel]", "[class*=swiper]", "[class*=photos]"]:
    for container in soup.select(sel):
        for img in container.find_all("img"):
            src = img.get("data-src") or img.get("data-lazy-src") or img.get("src")
            if src and not src.startswith("data:"):
                gallery_imgs.append(src)
        if gallery_imgs:
            break
diag.append(f"  gallery-like <img> candidates: {len(gallery_imgs)}")
for u in gallery_imgs[:5]:
    diag.append(f"    {u}")

# CDN image URLs (property.co.zw likely uses a media subdomain)
cdn_matches = re.findall(r'https://[^"\'\s<>]*(?:images?|media|cdn|photo|uploads?)[^"\'\s<>]*\.(?:jpe?g|png|webp)', r.text, re.I)
diag.append(f"  CDN-style image URLs in HTML: {len(set(cdn_matches))}")
for u in list(dict.fromkeys(cdn_matches))[:5]:
    diag.append(f"    {u}")

# --- 8. location ---
diag.append("\n[8] LOCATION candidates")
if ld:
    for d in ld:
        addr = d.get("address")
        if isinstance(addr, dict):
            diag.append(f"  JSON-LD address: {json.dumps(addr, ensure_ascii=False)[:300]}")
            break
# breadcrumb
for el in soup.select("[class*=breadcrumb] a, nav a"):
    t = el.get_text(strip=True)
    if t and len(t) < 40 and t.lower() not in ("home", "buy", "rent"):
        diag.append(f"  nav link: {t!r}")

# --- 9. agent ---
diag.append("\n[9] AGENT / AGENCY candidates")
for a in soup.find_all("a", href=True):
    h = a["href"]
    if re.search(r"/(agents?|agencies|agency|estate-agents?|companies)/", h):
        diag.append(f"  agent link: {a.get_text(' ', strip=True)[:60]!r} -> {h[:80]}")
        break

# --- 10. "Last Updated" / date ---
diag.append("\n[10] DATE / LAST UPDATED candidates")
m = re.search(r"(?:Last Updated|Updated|Posted|Listed)\s*[:\-]?\s*[\d]{1,2}\s+\w{3,9}\s+\d{4}", r.text, re.I)
diag.append(f"  match: {m.group(0) if m else 'NOT FOUND'}")

# --- 11. Top-level structural summary ---
diag.append("\n[11] STRUCTURAL SUMMARY (top-level containers)")
for tag in soup.find_all(["main", "article", "section"]):
    t = tag.get_text(" ", strip=True)
    if len(t) > 200:
        diag.append(f"  <{tag.name}> class={tag.get('class')} id={tag.get('id')} ({len(t)} chars)")
        if len([d for d in diag if d.startswith("  <")]) > 10:
            break

# ------------------------------------------------------------ write & print
report = "\n".join(diag)
DIAG_FILE.write_text(report, encoding="utf-8")

print("=" * 70)
print("DIAGNOSTIC REPORT")
print("=" * 70)
print(report)
print("\n" + "=" * 70)
print(f"Report saved to: {DIAG_FILE}")
print(f"HTML saved to  : {HTML_FILE}")