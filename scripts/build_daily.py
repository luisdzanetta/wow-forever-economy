"""Build the daily Umbral Market analysis table."""

import csv
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
UMBRAL_PATH = ROOT / "data" / "umbral" / "daily.csv"
BASKET_PATH = ROOT / "basket.md"
HOUSES_PATH = ROOT / "houses.csv"
OUTPUT_DIR = ROOT / "data" / "processed"
OUTPUT_PATH = OUTPUT_DIR / "daily_prices.csv"
BASELINE_DAYS = [
    date(2026, 12, day).isoformat()
    for day in range(2, 9)
]
OUTPUT_FIELDS = [
    "date",
    "house_id",
    "ruleset",
    "faction",
    "item_id",
    "item_name",
    "category",
    "group",
    "tag",
    "price_gold",
    "minp_gold",
    "qty",
    "liquid",
    "has_baseline",
    "first_seen",
]


def utc_date(timestamp):
    return timestamp[:10]


def load_item_dimensions():
    dimensions = {}
    header = None

    with BASKET_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            cells = [
                cell.strip()
                for cell in line.strip().strip("|").split("|")
            ]
            if not cells:
                continue
            if len(cells) >= 6 and cells[0] == "Category":
                header = {
                    name: index
                    for index, name in enumerate(cells)
                }
                continue
            if header is None or len(cells) <= header["Item id"]:
                continue

            try:
                item_id = int(cells[header["Item id"]])
            except ValueError:
                continue

            status = (
                cells[header["Status"]]
                if "Status" in header and len(cells) > header["Status"]
                else ""
            )
            if status.lower().startswith("drop"):
                continue

            dimensions[item_id] = {
                "item_name": cells[header["Item"]],
                "category": cells[header["Category"]],
                "group": cells[header["Group"]],
                "tag": cells[header["Tag"]],
            }

    return dimensions


def load_house_dimensions():
    dimensions = {}
    with HOUSES_PATH.open("r", newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            dimensions[int(row["house_id"])] = {
                "ruleset": row["ruleset"],
                "faction": row["faction"],
            }
    return dimensions


def load_liquidity_profiles():
    baseline_qty = defaultdict(list)
    first_seen = {}
    all_pairs = set()

    with UMBRAL_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {"ts", "house_id", "item_id", "qty"}
        missing = required - set(reader.fieldnames or ())
        if missing:
            raise ValueError(
                f"{UMBRAL_PATH} is missing columns: {', '.join(sorted(missing))}"
            )

        for row in reader:
            pair = (row["house_id"], row["item_id"])
            all_pairs.add(pair)
            day = utc_date(row["ts"])

            if pair not in first_seen or day < first_seen[pair]:
                first_seen[pair] = day

            if day in BASELINE_DAYS:
                baseline_qty[(pair, day)].append(float(row["qty"]))

    profiles = {}
    for pair in all_pairs:
        daily_quantities = []
        for day in BASELINE_DAYS:
            quantities = baseline_qty.get((pair, day), [])
            if quantities:
                daily_quantities.append(statistics.median(quantities))

        profile = {
            "days": len(daily_quantities),
            "qty": (
                statistics.median(daily_quantities)
                if daily_quantities
                else 0
            ),
            "has_baseline": bool(daily_quantities),
            "first_seen": first_seen[pair],
        }
        profile["liquid"] = profile["days"] >= 6 and profile["qty"] >= 10
        profiles[pair] = profile

    return profiles


def load_umbral_daily_rows():
    rows = {}
    with UMBRAL_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {"ts", "house_id", "item_id", "med", "minp", "qty"}
        missing = required - set(reader.fieldnames or ())
        if missing:
            raise ValueError(
                f"{UMBRAL_PATH} is missing columns: {', '.join(sorted(missing))}"
            )

        for row in reader:
            key = (
                utc_date(row["ts"]),
                row["house_id"],
                row["item_id"],
            )
            rows[key] = row

    return rows


def format_gold(copper):
    return f"{float(copper) / 10000:.6f}".rstrip("0").rstrip(".")


def build_output():
    item_dimensions = load_item_dimensions()
    house_dimensions = load_house_dimensions()
    profiles = load_liquidity_profiles()
    umbral_rows = load_umbral_daily_rows()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()

        for key in sorted(
            umbral_rows,
            key=lambda value: (value[0], int(value[1]), int(value[2]))
        ):
            day, house_id, item_id = key
            row = umbral_rows[key]
            pair = (house_id, item_id)
            profile = profiles[pair]
            item = item_dimensions.get(
                int(item_id),
                {
                    "item_name": "",
                    "category": "",
                    "group": "",
                    "tag": "",
                },
            )
            house = house_dimensions.get(
                int(house_id),
                {"ruleset": "", "faction": ""},
            )

            writer.writerow(
                {
                    "date": day,
                    "house_id": house_id,
                    "ruleset": house["ruleset"],
                    "faction": house["faction"],
                    "item_id": item_id,
                    "item_name": item["item_name"],
                    "category": item["category"],
                    "group": item["group"],
                    "tag": item["tag"],
                    "price_gold": format_gold(row["med"]),
                    "minp_gold": format_gold(row["minp"]),
                    "qty": row["qty"],
                    "liquid": "true" if profile["liquid"] else "false",
                    "has_baseline": (
                        "true" if profile["has_baseline"] else "false"
                    ),
                    "first_seen": profile["first_seen"],
                }
            )

    return umbral_rows, profiles


def print_summary(umbral_rows, profiles):
    dates = [key[0] for key in umbral_rows]
    liquid_pairs = sum(1 for profile in profiles.values() if profile["liquid"])

    print(f"Number of lines: {len(umbral_rows)}")
    print(f"Date range: {min(dates)} to {max(dates)}")
    print(f"Liquid pairs: {liquid_pairs}")

    item_dimensions = load_item_dimensions()
    items = {}
    for (house_id, item_id), profile in profiles.items():
        item_id_int = int(item_id)
        item = items.setdefault(
            item_id_int,
            {
                "houses": set(),
                "houses_with_baseline": 0,
                "first_seen_any": profile["first_seen"],
                "has_pair_without_baseline": False,
            },
        )
        item["houses"].add(house_id)
        if profile["has_baseline"]:
            item["houses_with_baseline"] += 1
        else:
            item["has_pair_without_baseline"] = True
        item["first_seen_any"] = min(
            item["first_seen_any"],
            profile["first_seen"],
        )

    items_without_baseline = []
    for item_id, item in items.items():
        if not item["has_pair_without_baseline"]:
            continue
        if item["first_seen_any"] >= "2026-12-09":
            item_class = "new_after_raids"
        elif item["houses_with_baseline"] > 0:
            item_class = "partial"
        else:
            item_class = "intermittent"
        dimensions = item_dimensions.get(item_id, {"item_name": ""})
        items_without_baseline.append(
            {
                "item_id": item_id,
                "item_name": dimensions["item_name"],
                "houses_total": len(item["houses"]),
                "houses_with_baseline": item["houses_with_baseline"],
                "first_seen_any": item["first_seen_any"],
                "class": item_class,
            }
        )

    items_without_baseline.sort(
        key=lambda item: (item["class"], item["first_seen_any"])
    )
    print("Items with at least one pair without baseline:")
    print(
        f"{'item_id':>8} {'item_name':<35} {'houses_total':>12} "
        f"{'houses_with_baseline':>20} {'first_seen_any':<14} {'class':<16}"
    )
    for item in items_without_baseline:
        print(
            f"{item['item_id']:>8} "
            f"{item['item_name']:<35} "
            f"{item['houses_total']:>12} "
            f"{item['houses_with_baseline']:>20} "
            f"{item['first_seen_any']:<14} "
            f"{item['class']:<16}"
        )


def main():
    umbral_rows, profiles = build_output()
    print_summary(umbral_rows, profiles)


if __name__ == "__main__":
    main()
