"""Compare Umbral Market daily prices with our auction snapshots."""

import csv
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_DIR = ROOT / "data" / "snapshots"
UMBRAL_PATH = ROOT / "data" / "umbral" / "daily.csv"
UMBRAL_FIELDS = ("med", "mkt", "minp")
SNAPSHOT_REQUIRED_FIELDS = {
    "snapshot_utc",
    "house_id",
    "item_id",
    "source",
    "median_unit_price",
}
UMBRAL_REQUIRED_FIELDS = {"ts", "house_id", "item_id", *UMBRAL_FIELDS}


def parse_utc_day(value):
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc).date().isoformat()


def read_csv_rows(path, required_fields):
    with path.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        missing = required_fields - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{path} is missing columns: {', '.join(sorted(missing))}")
        yield from reader


def load_our_daily_prices():
    snapshot_prices = defaultdict(list)
    for path in sorted(SNAPSHOT_DIR.glob("*.csv")):
        for row in read_csv_rows(path, SNAPSHOT_REQUIRED_FIELDS):
            key = (
                parse_utc_day(row["snapshot_utc"]),
                row["house_id"],
                row["item_id"],
                row["source"],
            )
            snapshot_prices[key].append(float(row["median_unit_price"]))

    return {
        key: statistics.median(prices)
        for key, prices in snapshot_prices.items()
    }


def load_umbral_daily_prices():
    prices = {}
    for row in read_csv_rows(UMBRAL_PATH, UMBRAL_REQUIRED_FIELDS):
        key = (parse_utc_day(row["ts"]), row["house_id"], row["item_id"])
        prices[key] = {field: float(row[field]) for field in UMBRAL_FIELDS}
    return prices


def pair_prices(our_prices, umbral_prices):
    pairs = []
    for (day, house_id, item_id, source), our_price in sorted(our_prices.items()):
        umbral = umbral_prices.get((day, house_id, item_id))
        if umbral is None:
            continue
        if our_price == 0:
            raise ValueError(
                f"Our median price is zero for {day}, house {house_id}, "
                f"item {item_id}, source {source}; percentage difference is undefined"
            )
        pairs.append(
            {
                "date": day,
                "house_id": house_id,
                "item_id": item_id,
                "source": source,
                "our_price": our_price,
                "umbral": umbral,
            }
        )
    return pairs


def percentage_difference(umbral_price, our_price):
    return (umbral_price - our_price) / our_price


def print_summary(pairs):
    sources = sorted({pair["source"] for pair in pairs})
    print("=== Comparison by source ===")
    print(
        f"{'source':<12} {'field':<8} {'pairs':>8} "
        f"{'median_diff_pct':>18} {'abs_diff_under_10_pct':>24}"
    )
    for source in sources:
        source_pairs = [pair for pair in pairs if pair["source"] == source]
        for field in UMBRAL_FIELDS:
            differences = [
                percentage_difference(pair["umbral"][field], pair["our_price"])
                for pair in source_pairs
            ]
            under_10 = sum(abs(difference) < 0.10 for difference in differences)
            median_difference = statistics.median(differences)
            share_under_10 = 100 * under_10 / len(differences)
            print(
                f"{source:<12} {field:<8} {len(differences):>8} "
                f"{median_difference * 100:>17.2f}% {share_under_10:>23.2f}%"
            )


def print_largest_med_differences(pairs):
    item_house_differences = defaultdict(list)
    item_house_dates = defaultdict(set)
    item_house_sources = defaultdict(set)
    for pair in pairs:
        key = (pair["item_id"], pair["house_id"])
        difference = percentage_difference(
            pair["umbral"]["med"], pair["our_price"]
        )
        item_house_differences[key].append(abs(difference))
        item_house_dates[key].add(pair["date"])
        item_house_sources[key].add(pair["source"])

    ranked = sorted(
        item_house_differences.items(),
        key=lambda item: (-statistics.median(item[1]), item[0][0], item[0][1]),
    )[:10]

    print("\n=== Top 10 item/house pairs by median absolute med difference ===")
    print(
        f"{'item_id':>8} {'house_id':>8} {'days':>6} "
        f"{'source':<18} {'median_abs_diff_pct':>21}"
    )
    for (item_id, house_id), differences in ranked:
        sources = ",".join(sorted(item_house_sources[(item_id, house_id)]))
        median_absolute_difference = statistics.median(differences) * 100
        print(
            f"{item_id:>8} {house_id:>8} "
            f"{len(item_house_dates[(item_id, house_id)]):>6} "
            f"{sources:<18} {median_absolute_difference:>20.2f}%"
        )


def main():
    our_prices = load_our_daily_prices()
    umbral_prices = load_umbral_daily_prices()
    pairs = pair_prices(our_prices, umbral_prices)

    if not pairs:
        print("No matching day/house/item pairs were found.")
        return

    print(f"Matched day/house/item/source pairs: {len(pairs)}")
    print_summary(pairs)
    print_largest_med_differences(pairs)


if __name__ == "__main__":
    main()
