"""Hourly collector: one snapshot of every WoW: Forever auction house.

What the API showed (Dec 11, 2026):
- Every ruleset returns the same 15 house ids, so houses are listed once.
- /ruleset/{r}/auctions/{house} only holds items that don't stack (quantity 1).
- Stackable items (potions, elixirs, food...) are at
  /ruleset/{r}/auctions/{house}/commodities.

Keeps only the items listed in basket.md and stores one summary row per
item, auction house, source and snapshot. Raw snapshots are too big for git
(about 15 MB per house), so they are not kept.

Output: data/snapshots/YYYY-MM-DD.csv (one file per UTC day, appended every hour)
"""

import csv
import os
import re
import statistics
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()
REGION = os.getenv("BNET_REGION", "us")
API = f"https://{REGION}.api.blizzard.com"
NS = f"dynamic-forever-{REGION}"
ROOT = Path(__file__).resolve().parent.parent

FIELDS = [
    "snapshot_utc", "region", "house_id", "house_name", "source", "item_id",
    "n_auctions", "total_quantity", "min_unit_price", "p25_unit_price", "median_unit_price",
]


def load_basket() -> set[int]:
    """Read item ids from the 'Item id' column of the tables in basket.md.
    Rows whose Status starts with 'drop' are skipped."""
    ids = set()
    for line in (ROOT / "basket.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and re.fullmatch(r"\d+", cells[3]):
            status = cells[5].lower() if len(cells) > 5 else ""
            if not status.startswith("drop"):
                ids.add(int(cells[3]))
    return ids


def get_token() -> str:
    resp = requests.post(
        "https://oauth.battle.net/token",
        data={"grant_type": "client_credentials"},
        auth=(os.environ["BNET_CLIENT_ID"], os.environ["BNET_CLIENT_SECRET"]),
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def get(path: str, token: str, tries: int = 3) -> dict | None:
    for attempt in range(tries):
        r = requests.get(
            f"{API}{path}",
            params={"namespace": NS, "locale": "en_US"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=120,
        )
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:
            return None
        if r.status_code == 403:
            r.raise_for_status()
        time.sleep(5 * (attempt + 1))  # 429 or 5xx: wait and retry
    r.raise_for_status()


def summarize(auctions: list[dict], basket: set[int]) -> dict[int, dict]:
    """Unit price = unit_price (commodities) or buyout / quantity (items).
    Auctions without a price are skipped."""
    prices = defaultdict(list)
    qty = defaultdict(int)
    count = defaultdict(int)
    for a in auctions:
        item_id = a["item"]["id"]
        if item_id not in basket:
            continue
        q = a.get("quantity", 1) or 1
        if a.get("unit_price"):
            unit = a["unit_price"]
        elif a.get("buyout"):
            unit = a["buyout"] / q
        else:
            continue
        prices[item_id].append(unit)
        qty[item_id] += q
        count[item_id] += 1

    out = {}
    for item_id, p in prices.items():
        p.sort()
        out[item_id] = {
            "n_auctions": count[item_id],
            "total_quantity": qty[item_id],
            "min_unit_price": round(p[0]),
            "p25_unit_price": round(p[len(p) // 4]),
            "median_unit_price": round(statistics.median(p)),
        }
    return out


def recent_snapshot_exists(minutes: int = 40) -> bool:
    """Skip collection if a snapshot timestamp is recent enough."""
    latest = None
    for path in (ROOT / "data" / "snapshots").glob("*.csv"):
        with path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    stamp = datetime.fromisoformat(row["snapshot_utc"].replace("Z", "+00:00"))
                except (KeyError, TypeError, ValueError):
                    continue
                if latest is None or stamp > latest:
                    latest = stamp
    if latest is None:
        return False
    return datetime.now(timezone.utc) - latest < timedelta(minutes=minutes)


def main() -> None:
    if recent_snapshot_exists():
        print("snapshot from the last 40 minutes exists; skipping")
        return
    basket = load_basket()
    token = get_token()
    snapshot = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []

    # Every ruleset lists the same houses, so one index is enough.
    houses = get("/data/wow/ruleset/2/auctions/", token) or {"auctions": []}
    for h in houses["auctions"]:
        hid = h["id"]
        for source, path in [
            ("item", f"/data/wow/ruleset/2/auctions/{hid}"),
            ("commodity", f"/data/wow/ruleset/2/auctions/{hid}/commodities"),
        ]:
            data = get(path, token)
            auctions = (data or {}).get("auctions", [])
            if not auctions:
                continue
            if source == "commodity" and hid == houses["auctions"][0]["id"]:
                print("example commodity auction:", auctions[0])
            for item_id, stats in summarize(auctions, basket).items():
                rows.append({
                    "snapshot_utc": snapshot, "region": REGION, "house_id": hid,
                    "house_name": h.get("name", ""), "source": source,
                    "item_id": item_id, **stats,
                })
            print(f"house {hid} {source}: {len(auctions)} auctions")

    out = ROOT / "data" / "snapshots" / f"{snapshot[:10]}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    new_file = not out.exists()
    with out.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} rows written to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()