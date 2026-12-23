"""Print the liquidity profile of Umbral Market item/house pairs."""

import csv
import statistics
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
UMBRAL_PATH = ROOT / "data" / "umbral" / "daily.csv"
BASKET_PATH = ROOT / "basket.md"
BASELINE_DAYS = [
    date(2026, 12, day).isoformat()
    for day in range(2, 9)
]


def percentile(values, percent):
    if not values:
        raise ValueError("Cannot calculate a percentile of an empty list")

    ordered = sorted(values)
    position = (len(ordered) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def utc_date(timestamp):
    return timestamp[:10]


def load_liquidity_profiles():
    baseline_qty = defaultdict(list)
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
            if day in BASELINE_DAYS:
                qty = float(row["qty"])
                baseline_qty[(pair, day)].append(qty)

    profiles = {}
    for house_id, item_id in all_pairs:
        daily_quantities = []
        for day in BASELINE_DAYS:
            quantities = baseline_qty.get(((house_id, item_id), day), [])
            if quantities:
                daily_quantities.append(statistics.median(quantities))

        profiles[(house_id, item_id)] = {
            "days": len(daily_quantities),
            "qty": (
                statistics.median(daily_quantities)
                if daily_quantities
                else 0
            ),
        }

    return profiles


def load_active_basket_categories():
    categories = {}
    status_column = None

    with BASKET_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) >= 6:
                if cells[0] == "Category" and cells[3] == "Item id":
                    status_column = 5
                elif cells[3].isdigit():
                    status = cells[status_column] if status_column else ""
                    if not status.lower().startswith("drop"):
                        categories[int(cells[3])] = cells[0]

    return categories


def print_coverage(profiles):
    coverage = Counter(profile["days"] for profile in profiles.values())
    print("=== Coverage: pairs by baseline days ===")
    print(f"{'days':>4} {'pairs':>8}")
    for day_count in range(7, -1, -1):
        print(f"{day_count:>4} {coverage[day_count]:>8}")


def print_qty_percentiles(profiles):
    quantity_medians = [profile["qty"] for profile in profiles.values()]
    print("\n=== Median qty percentiles ===")
    print(f"{'percentile':>10} {'qty':>12}")
    for percent in (10, 25, 50, 75, 90):
        value = percentile(quantity_medians, percent)
        print(f"{percent:>9}% {value:>12.2f}")


def print_filters(profiles):
    filters = (
        ("days >= 6, qty >= 5", lambda p: p["days"] >= 6 and p["qty"] >= 5),
        ("days >= 6, qty >= 10", lambda p: p["days"] >= 6 and p["qty"] >= 10),
        ("days >= 6, qty >= 20", lambda p: p["days"] >= 6 and p["qty"] >= 20),
        ("days >= 7, qty >= 10", lambda p: p["days"] >= 7 and p["qty"] >= 10),
    )

    print("\n=== Liquidity filters: remaining pairs ===")
    print(f"{'filter':<24} {'pairs':>8}")
    for label, matches in filters:
        count = sum(1 for profile in profiles.values() if matches(profile))
        print(f"{label:<24} {count:>8}")

    return filters[1][1]


def print_categories(profiles, quantity_filter):
    categories = load_active_basket_categories()
    remaining_items = defaultdict(set)

    for (house_id, item_id), profile in profiles.items():
        if quantity_filter(profile):
            item_id_int = int(item_id)
            category = categories.get(item_id_int)
            if category:
                remaining_items[category].add(item_id_int)

    print("\n=== Distinct items by category (days >= 6, qty >= 10) ===")
    print(f"{'category':<20} {'items':>8}")
    for category in sorted(set(categories.values())):
        print(f"{category:<20} {len(remaining_items[category]):>8}")


def main():
    profiles = load_liquidity_profiles()
    print(f"Baseline: {BASELINE_DAYS[0]} to {BASELINE_DAYS[-1]} UTC")
    print(f"House/item pairs: {len(profiles)}")
    print_coverage(profiles)
    print_qty_percentiles(profiles)
    quantity_filter = print_filters(profiles)
    print_categories(profiles, quantity_filter)


if __name__ == "__main__":
    main()
