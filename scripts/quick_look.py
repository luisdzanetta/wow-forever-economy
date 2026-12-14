"""First look at the collected data: snapshot coverage and a few prices over time.

Reads every CSV in data/snapshots. Prices are the median unit price, in gold,
across the 12 active auction houses (one number per item per snapshot).
"""

import csv
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_DIR = ROOT / "data" / "snapshots"

ITEMS = {
    "13510": "Flask of the Titans",
    "13512": "Flask of Supreme Power",
    "274274": "Flask of Natural Aggression",
    "13444": "Major Mana Potion",
    "13446": "Major Healing Potion",
    "13457": "Greater Fire Protection",
    "13456": "Greater Frost Protection",
    "13454": "Greater Arcane Elixir",
}

rows = []
for path in sorted(SNAPSHOT_DIR.glob("*.csv")):
    with open(path, encoding="utf-8") as f:
        rows.extend(csv.DictReader(f))

# 1. Coverage: how many unique snapshots per day (24-hour target)
snaps_per_day = defaultdict(set)
for r in rows:
    snaps_per_day[r["snapshot_utc"][:10]].add(r["snapshot_utc"])
print("=== unique snapshots per day (24-hour target) ===")
for day, snaps in sorted(snaps_per_day.items()):
    print(f"{day}: {len(snaps)}")

# 2. Daily price per item: median across houses and snapshots of that day
prices = defaultdict(list)  # (item, day) -> median unit prices
for r in rows:
    if r["item_id"] in ITEMS:
        prices[(r["item_id"], r["snapshot_utc"][:10])].append(int(r["median_unit_price"]))

days = sorted(snaps_per_day)
print("\n=== median price in gold, by day ===")
print(f"{'item':30}" + "".join(f"{d[5:]:>10}" for d in days))
for item_id, name in ITEMS.items():
    cells = []
    for d in days:
        p = prices.get((item_id, d))
        cells.append(f"{statistics.median(p) / 10000:>10.2f}" if p else f"{'-':>10}")
    print(f"{name:30}" + "".join(cells))