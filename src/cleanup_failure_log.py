"""Compact failed_urls_scrape.txt to one entry per URL (keeps latest reason)."""
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IN   = ROOT / "data" / "raw" / "failed_urls_scrape.txt"
OUT  = ROOT / "data" / "raw" / "failed_urls_final.txt"

last_reason = {}     # url -> reason (last write wins)
for line in IN.read_text(encoding="utf-8", errors="replace").splitlines():
    line = line.strip()
    if not line or "\t" not in line:
        continue
    url, reason = line.split("\t", 1)
    last_reason[url.strip()] = reason.strip()

print(f"Unique failed URLs (deduped): {len(last_reason):,}")

# categorize
cat = defaultdict(list)
for url, reason in last_reason.items():
    if "no price in JSON-LD" in reason:
        cat["no_price"].append(url)
    elif "non-USD" in reason:
        cat["non_usd"].append(url)
    elif "HTTP 404" in reason or "HTTP 410" in reason:
        cat["gone"].append(url)
    elif "HTTP 429" in reason:
        cat["rate_limited"].append(url)
    elif "HTTP 5" in reason:
        cat["server_error"].append(url)
    elif "network:" in reason:
        cat["network"].append(url)
    else:
        cat["other"].append((url, reason))

print()
for k, v in cat.items():
    print(f"  {k:15s} {len(v):,}")

# write compact log
OUT.write_text(
    "\n".join(f"{u}\t{r}" for u, r in sorted(last_reason.items())),
    encoding="utf-8",
)
print(f"\nWritten: {OUT}")

# report on what really matters
print()
print("=" * 60)
print("INTERPRETATION")
print("=" * 60)
if cat["network"] or cat["rate_limited"] or cat["server_error"]:
    print("  → Retryable failures exist. Consider refetching these URLs.")
else:
    print("  → No retryable failures. All URLs already attempted successfully.")
print(f"  → {len(cat['no_price']):,} POA listings (no price) — permanently excluded")
print(f"  → {len(cat['non_usd']):,} non-USD listings — permanently excluded")
print(f"  → {len(cat['gone']):,} HTTP 404/410 — listings removed from site")