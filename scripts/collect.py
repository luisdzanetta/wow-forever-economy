"""Hourly collector: one snapshot of every WoW: Forever auction house.

Keeps only the items listed in basket.md and stores one summary row per
item, auction house and snapshot. Raw snapshots are too big for git
(about 15 MB per house), so they are not kept.

Output: data/daily/YYYY-MM-DD.csv (one file per UTC day, appended every hour)
"""

import csv
import os
import re
import statistics
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()
REGION = os.getenv("BNET_REGION", "us")
API = f"https://{REGION}.api.blizzard.com"
NS = f"dynamic-forever-{REGION}"
ROOT = Path(__file__).resolve().parent.parent

FIELDS = [
    "snapshot_utc", "region", "ruleset_id", "house_id", "house_name", "item_id",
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
        time.sleep(5 * (attempt + 1))  # 429 or 5xx: wait and retry
    print(f"gave up on {path} (HTTP {r.status_code})", file=sys.stderr)
    return None


def summarize(auctions: list[dict], basket: set[int]) -> dict[int, dict]:
    """Unit price = buyout / quantity. Auctions without buyout are skipped."""
    prices = defaultdict(list)
    qty = defaultdict(int)
    count = defaultdict(int)
    for a in auctions:
        item_id = a["item"]["id"]
        if item_id not in basket or not a.get("buyout"):
            continue
        q = a.get("quantity", 1) or 1
        prices[item_id].append(a["buyout"] / q)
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


def main() -> None:
    basket = load_basket()
    token = get_token()
    snapshot = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []

    rulesets = get("/data/wow/ruleset/index", token) or {"rulesets": []}
    for rs in rulesets["rulesets"]:
        rid = rs["id"]
        houses = get(f"/data/wow/ruleset/{rid}/auctions/", token) or {"auctions": []}
        for h in houses["auctions"]:
            data = get(f"/data/wow/ruleset/{rid}/auctions/{h['id']}", token)
            if not data or not data.get("auctions"):
                continue
            for item_id, stats in summarize(data["auctions"], basket).items():
                rows.append({
                    "snapshot_utc": snapshot, "region": REGION, "ruleset_id": rid,
                    "house_id": h["id"], "house_name": h.get("name", ""),
                    "item_id": item_id, **stats,
                })
            print(f"ruleset {rid} house {h['id']}: {len(data['auctions'])} auctions")

    out = ROOT / "data" / "daily" / f"{snapshot[:10]}.csv"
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