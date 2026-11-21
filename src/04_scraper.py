"""
04_scraper.py

Step 5 — Scrape property.co.zw listings (3,025 URL pool from Step 3c)
to CSV + photos + description files.

Primary extraction path: JSON-LD (structured data on every listing page).
Fallback extraction path: HTML + regex (bathrooms, garages, lounges, land size).

Outputs
-------
data/processed/listings.csv          — one row per listing (resumable)
images/{listing_id}_{n}.jpg          — up to MAX_PHOTOS per listing (JPG)
data/raw/failed_urls_scrape.txt      — failures (retryable vs. non-USD)
data/raw/sample_listings/            — HTML of scraped pages (debug only)

Usage
-----
    python src/04_scraper.py --limit 20 --debug     # pilot
    python src/04_scraper.py                        # full run (resumable)
"""

import argparse
import csv
import io
import json
import re
import time
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------- config
HEADERS = {
    "User-Agent": (
        "HDSC405-AcademicScraper/1.0 "
        "(University of Zimbabwe; student R234715K; "
        "contact King.Chingaona@students.uz.ac.zw)"
    )
}
PAUSE = 1.5
MAX_PHOTOS = 3

ROOT = Path(__file__).resolve().parent.parent
URL_FILE     = ROOT / "data" / "raw" / "house_urls_all_expanded.txt"
CSV_FILE     = ROOT / "data" / "processed" / "listings.csv"
FAILED_FILE  = ROOT / "data" / "raw" / "failed_urls_scrape.txt"
IMG_DIR      = ROOT / "images"
SAMPLE_DIR   = ROOT / "data" / "raw" / "sample_listings"

for d in (CSV_FILE.parent, IMG_DIR, SAMPLE_DIR):
    d.mkdir(parents=True, exist_ok=True)

ACRE_SQM = 4046.86
HA_SQM   = 10000

# ---------------------------------------------------------------- schema
FIELDS = [
    "listing_id", "url", "scrape_date", "scrape_time", "date_posted",
    "price_usd", "price_currency_raw", "title", "house_type",
    "bedrooms", "bathrooms", "garages", "lounges",
    "floor_size_sqm", "land_size_sqm",
    "city", "suburb", "area",
    "latitude", "longitude",
    "description",
    "agency_name", "agency_slug",
    "n_photos_found", "photo_files",
    # amenity flags (extracted from description text — used by the model)
    "borehole", "swimming_pool", "solar_system", "generator",
    "electric_fence", "cctv", "alarm_system", "automated_gate",
    "cottage", "gazebo", "tennis_court", "study_room",
    "dining_room", "family_room", "walk_in_closet", "corner_stand",
    "gym", "solar_geyser", "smart_home",
]

FLAGS = {
    "borehole":       r"borehole|bore hole",
    "swimming_pool":  r"swimming pool|\bpool\b",
    "solar_system":   r"solar (?:system|panel|backup|power|inverter)|inverter",
    "generator":      r"generator",
    "electric_fence": r"electric fence|electrified",
    "cctv":           r"cctv|camera",
    "alarm_system":   r"\balarm\b",
    "automated_gate": r"(?:automated|electric|automatic|remote)[- ]?gate",
    "cottage":        r"cottage|flatlet|granny flat",
    "gazebo":         r"gazebo|\bboma\b",
    "tennis_court":   r"tennis",
    "study_room":     r"\bstudy\b|home office",
    "dining_room":    r"dining",
    "family_room":    r"family room|tv room|family lounge",
    "walk_in_closet": r"walk[- ]?in[- ]?(?:closet|wardrobe)|dressing room",
    "corner_stand":   r"corner (?:stand|plot)",
    "gym":            r"\bgym\b",
    "solar_geyser":   r"solar geyser",
    "smart_home":     r"smart home|home automation",
}

CITY_MAP = {
    "harare": "Harare", "harare north": "Harare", "harare south": "Harare",
    "harare east": "Harare", "harare west": "Harare", "harare cbd": "Harare",
    "bulawayo": "Bulawayo", "bulawayo north": "Bulawayo",
    "bulawayo south": "Bulawayo",
    "mutare": "Mutare", "gweru": "Gweru", "masvingo": "Masvingo",
    "chitungwiza": "Chitungwiza", "kwekwe": "Kwekwe", "kadoma": "Kadoma",
    "marondera": "Marondera", "bindura": "Bindura",
    "victoria falls": "Victoria Falls", "hwange": "Hwange",
    "chinhoyi": "Chinhoyi", "zvishavane": "Zvishavane",
}

NUM_WORDS = {
    "single": 1, "one": 1,
    "double": 2, "two": 2,
    "triple": 3, "three": 3,
    "four": 4,
}


# ---------------------------------------------------------------- helpers
def num(text):
    if text is None:
        return None
    m = re.search(r"[\d,]+(?:\.\d+)?", str(text))
    return float(m.group(0).replace(",", "")) if m else None


def to_int(text):
    v = num(text)
    return int(v) if v is not None else None


def num_word(tok):
    if tok is None:
        return None
    t = str(tok).strip().lower()
    if t in NUM_WORDS:
        return NUM_WORDS[t]
    if t.isdigit():
        return int(t)
    return None


def listing_id_from(url):
    m = re.search(r"/for-sale/[a-z\-]+?([a-z0-9]+)$", url)
    return m.group(1).upper() if m else url.rstrip("/").split("/")[-1].upper()


def house_type_from_url(url):
    for k in ["flats-apartments", "garden-flats", "townhouses", "houses"]:
        if f"/for-sale/{k}-" in url:
            return k
    return "other"


def city_from_region(region):
    if not region:
        return None
    r = region.lower().strip()
    if r in CITY_MAP:
        return CITY_MAP[r]
    for key, val in CITY_MAP.items():
        if key in r:
            return val
    return region.split(",")[0].strip()


def to_sqm(value, unit):
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    u = (unit or "").lower()
    if "sqm" in u or "m2" in u or "square met" in u or "m²" in u:
        return round(v)
    if "sqft" in u or "sq ft" in u or "square f" in u:
        return round(v * 0.092903)
    return round(v)


def land_size_from_text(text):
    if not text:
        return None
    t = text.lower().replace(",", "")
    for unit_pat, multiplier in [
        (r"([\d.]+)\s*(?:acres?|ac\b)", ACRE_SQM),
        (r"([\d.]+)\s*(?:hectares?|ha\b)", HA_SQM),
    ]:
        m = re.search(unit_pat, t)
        if m:
            try:
                return round(float(m.group(1)) * multiplier)
            except ValueError:
                pass
    for pat in [
        r"([\d.]+)\s*(?:sqm|sq\.?\s*m\b|m2\b|m²|square met)",
        r"(?:stand|plot|land|site)(?:\s+size)?\s*(?:of|is|:)?\s*([\d.]+)",
        r"([\d.]+)\s*(?:square metres?|sq metres?)",
    ]:
        m = re.search(pat, t)
        if m:
            try:
                v = float(m.group(1))
                if 50 <= v <= 500000:
                    return round(v)
            except ValueError:
                pass
    return None


# ---------------------------------------------------------------- JSON-LD
def get_jsonld(soup):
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


def jsonld_extract(ld):
    """Extract known fields from the flat list of JSON-LD dicts."""
    out = {
        "price": None, "currency": None,
        "bedrooms": None, "bathrooms": None,
        "date_posted": None,
        "suburb": None, "region": None,
        "latitude": None, "longitude": None,
        "description": None, "floor_value": None, "floor_unit": None,
        "images": [], "seller": None,
    }
    for d in ld:
        offers = d.get("offers")
        offers_list = offers if isinstance(offers, list) else [offers] if offers else []
        for o in offers_list:
            if isinstance(o, dict):
                if o.get("price") and out["price"] is None:
                    try:
                        out["price"] = float(o["price"])
                    except (TypeError, ValueError):
                        pass
                if o.get("priceCurrency") and out["currency"] is None:
                    out["currency"] = o["priceCurrency"]
        if d.get("numberOfBedrooms") and out["bedrooms"] is None:
            out["bedrooms"] = to_int(d["numberOfBedrooms"])
        if d.get("datePosted") and out["date_posted"] is None:
            out["date_posted"] = d["datePosted"]
        addr = d.get("address")
        if isinstance(addr, dict):
            if addr.get("addressLocality") and out["suburb"] is None:
                out["suburb"] = addr["addressLocality"]
            if addr.get("addressRegion") and out["region"] is None:
                out["region"] = addr["addressRegion"]
        desc = d.get("description")
        if isinstance(desc, str) and len(desc) > 60 and out["description"] is None:
            out["description"] = desc.strip()
        fs = d.get("floorSize")
        if isinstance(fs, dict):
            if fs.get("value") and out["floor_value"] is None:
                out["floor_value"] = fs["value"]
            if fs.get("unitText") and out["floor_unit"] is None:
                out["floor_unit"] = fs["unitText"]
        im = d.get("image")
        if im:
            ims = im if isinstance(im, list) else [im]
            for u in ims:
                if isinstance(u, dict):
                    u = u.get("url")
                if isinstance(u, str) and u not in out["images"]:
                    out["images"].append(u)
        seller = d.get("seller")
        if isinstance(seller, dict) and seller.get("name") and out["seller"] is None:
            out["seller"] = seller["name"]

        # `about` sub-object: bathrooms, geo coords, and (sometimes) more fields
        about = d.get("about")
        if isinstance(about, dict):
            nb = about.get("numberOfBathroomsTotal") or about.get("numberOfBathrooms")
            if nb is not None and out["bathrooms"] is None:
                try:
                    out["bathrooms"] = int(float(nb))
                except (TypeError, ValueError):
                    pass
            if about.get("numberOfBedrooms") and out["bedrooms"] is None:
                out["bedrooms"] = to_int(about["numberOfBedrooms"])
            fs2 = about.get("floorSize")
            if isinstance(fs2, dict):
                if fs2.get("value") and out["floor_value"] is None:
                    out["floor_value"] = fs2["value"]
                if fs2.get("unitText") and out["floor_unit"] is None:
                    out["floor_unit"] = fs2["unitText"]
            geo = about.get("geo")
            if isinstance(geo, dict):
                if geo.get("latitude") is not None and out["latitude"] is None:
                    try:
                        out["latitude"] = float(geo["latitude"])
                    except (TypeError, ValueError):
                        pass
                if geo.get("longitude") is not None and out["longitude"] is None:
                    try:
                        out["longitude"] = float(geo["longitude"])
                    except (TypeError, ValueError):
                        pass
            if isinstance(about.get("description"), str) and len(about["description"]) > 60 and out["description"] is None:
                out["description"] = about["description"].strip()
    return out


# ---------------------------------------------------------------- HTML/text fallbacks
def bathrooms_from_html(soup):
    text = soup.get_text(" ", strip=True)
    m = re.search(r"(\d+)\s*(?:bathroom|bath\b)", text, re.I)
    return int(m.group(1)) if m else None


def garages_from_text(text):
    """
    Extract garage count from description text.
    Handles: '2 garages', 'two garages', 'double garage', 'lock-up garage',
             'single garage', 'triple garage', 'garage and carport'.
    """
    if not text:
        return None
    t = text.lower()
    m = re.search(
        r"\b(\d+|one|two|three|four|single|double|triple)\s*[- ]?"
        r"(?:lock[- ]?up\s+|en[- ]?suite\s+|detached\s+|attached\s+)?"
        r"garage",
        t,
    )
    if m:
        v = num_word(m.group(1))
        if v is not None:
            return v
    if re.search(r"garage", t):
        return 1
    return None


def lounges_from_text(text):
    """
    Extract lounge count from description text.
    Handles: '2 lounges', 'two lounges', 'open plan lounge', 'spacious lounge'.
    """
    if not text:
        return None
    t = text.lower()
    m = re.search(
        r"\b(\d+|one|two|three|four)\s*[- ]?"
        r"(?:spacious\s+|open[- ]plan\s+|main\s+|formal\s+)?"
        r"(?:lounge|living room)",
        t,
    )
    if m:
        v = num_word(m.group(1))
        if v is not None:
            return v
    if re.search(r"lounge|living room", t):
        return 1
    return None


def agency_from_html(soup):
    for a in soup.find_all("a", href=True):
        h = a["href"]
        if "/estate-agents/" in h:
            name = a.get_text(" ", strip=True)
            slug = h.rstrip("/").split("/")[-1]
            return name, slug
    return None, None


def extract_flags(text):
    if not text:
        return {k: 0 for k in FLAGS}
    t = text.lower()
    return {k: int(bool(re.search(p, t))) for k, p in FLAGS.items()}


# ---------------------------------------------------------------- photo (JPG)
def full_size_url(thumb_url):
    return re.sub(r"_thumbnail\d+(\.\w+)$", r"\1", thumb_url)


def download_photo_as_jpg(url, dest_path):
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        time.sleep(PAUSE)
        if r.status_code != 200 or len(r.content) < 2000:
            return False
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(r.content))
            if img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGBA")
                background = Image.new("RGB", img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
                img = background
            else:
                img = img.convert("RGB")
            img.save(dest_path, "JPEG", quality=88, optimize=True)
        except Exception:
            return False
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- per-listing
def scrape_listing(url, debug=False):
    row = {f: None for f in FIELDS}
    lid = listing_id_from(url)
    now = datetime.now()
    row.update(
        listing_id=lid, url=url,
        scrape_date=now.strftime("%Y-%m-%d"),
        scrape_time=now.strftime("%H:%M:%S"),
        house_type=house_type_from_url(url),
    )

    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        time.sleep(PAUSE)
    except Exception as e:
        return row, f"network: {type(e).__name__}", False

    if r.status_code != 200:
        return row, f"HTTP {r.status_code}", False

    if debug:
        (SAMPLE_DIR / f"{lid}.html").write_text(r.text, encoding="utf-8")

    soup = BeautifulSoup(r.text, "html.parser")
    ld = get_jsonld(soup)
    j = jsonld_extract(ld)

    if j["currency"] and j["currency"].upper() != "USD":
        return row, f"non-USD ({j['currency']})", False
    if j["price"] is None:
        return row, "no price in JSON-LD", False

    row["price_usd"] = j["price"]
    row["price_currency_raw"] = j["currency"]
    row["date_posted"] = j["date_posted"]
    row["bedrooms"] = j["bedrooms"]
    row["suburb"] = j["suburb"]
    row["area"] = j["region"]
    row["city"] = city_from_region(j["region"])
    row["floor_size_sqm"] = to_sqm(j["floor_value"], j["floor_unit"])
    row["latitude"] = j["latitude"]
    row["longitude"] = j["longitude"]

    h1 = soup.find("h1")
    row["title"] = h1.get_text(" ", strip=True) if h1 else None

    desc = j["description"]
    if not desc:
        for el in soup.find_all(["div", "section", "article"]):
            cls = " ".join(el.get("class", [])).lower()
            if "description" in cls:
                t = el.get_text(" ", strip=True)
                if len(t) > 80:
                    desc = t
                    break
    row["description"] = desc
    row["land_size_sqm"] = land_size_from_text(desc)

    row["bathrooms"] = j["bathrooms"] or bathrooms_from_html(soup)
    row["garages"] = garages_from_text(desc)
    row["lounges"] = lounges_from_text(desc)

    agency_name, agency_slug = agency_from_html(soup)
    row["agency_name"] = agency_name or j["seller"]
    row["agency_slug"] = agency_slug

    row.update(extract_flags(desc))

    photos = j["images"][:MAX_PHOTOS * 2]
    saved = []
    for thumb in photos:
        if len(saved) >= MAX_PHOTOS:
            break
        dest = IMG_DIR / f"{lid}_{len(saved) + 1}.jpg"
        ok = (download_photo_as_jpg(full_size_url(thumb), str(dest))
              or download_photo_as_jpg(thumb, str(dest)))
        if ok:
            saved.append(dest.name)
    row["photo_files"] = "|".join(saved)
    row["n_photos_found"] = len(j["images"])
    return row, None, True


# ---------------------------------------------------------------- main
def run(limit=0, debug=False):
    urls = [u.strip() for u in URL_FILE.read_text(encoding="utf-8").splitlines() if u.strip()]
    done = set()
    if CSV_FILE.exists():
        with CSV_FILE.open(encoding="utf-8", newline="") as f:
            done = {r["listing_id"] for r in csv.DictReader(f)}
    todo = [u for u in urls if listing_id_from(u) not in done]
    if limit:
        todo = todo[:limit]
    print(f"URLs total     : {len(urls):,}")
    print(f"Already done   : {len(done):,}")
    print(f"To fetch       : {len(todo):,}\n")

    new_file = not CSV_FILE.exists()
    ok_count, fail_count = 0, 0
    with CSV_FILE.open("a", encoding="utf-8", newline="") as fout, \
         FAILED_FILE.open("a", encoding="utf-8") as ferr:
        writer = csv.DictWriter(fout, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        for i, url in enumerate(todo, 1):
            row, err, ok = scrape_listing(url, debug=debug)
            if ok:
                writer.writerow(row)
                fout.flush()
                ok_count += 1
            else:
                ferr.write(f"{url}\t{err}\n")
                ferr.flush()
                fail_count += 1
            if i % 25 == 0 or i == len(todo):
                print(f"  {i:>5}/{len(todo):<5}  ok={ok_count}  fail={fail_count}")
    print(f"\nDone.  ok={ok_count}  fail={fail_count}")
    print(f"CSV: {CSV_FILE}")
    print(f"Failures logged to: {FAILED_FILE}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only fetch N listings")
    ap.add_argument("--debug", action="store_true", help="save raw HTML of scraped pages")
    args = ap.parse_args()
    run(limit=args.limit, debug=args.debug)