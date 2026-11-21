"""Compress images/ to 512x512 quality 75 for GitHub commit (~2.4 GB → ~400 MB)."""
from pathlib import Path
from PIL import Image

SRC = Path(__file__).resolve().parent.parent / "images"
DST = Path(__file__).resolve().parent.parent / "images_compressed"
DST.mkdir(exist_ok=True)

files = list(SRC.glob("*.jpg"))
total_saved = 0
for i, p in enumerate(files, 1):
    try:
        img = Image.open(p).convert("RGB")
        img.thumbnail((512, 512))
        out = DST / p.name
        img.save(out, "JPEG", quality=75, optimize=True)
        total_saved += p.stat().st_size - out.stat().st_size
    except Exception as e:
        print(f"  FAIL {p.name}: {e}")
    if i % 500 == 0:
        print(f"  {i}/{len(files)}  saved {total_saved/1e6:.0f} MB")
print(f"Done. Saved {total_saved/1e9:.2f} GB total.")
print(f"Compressed images in: {DST}")