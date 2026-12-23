"""Build category-level daily price indices and charts."""

import csv
import statistics
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent.parent
INPUT_PATH = ROOT / "data" / "processed" / "daily_prices.csv"
EVENTS_PATH = ROOT / "data" / "events.csv"
OUTPUT_DIR = ROOT / "data" / "processed"
FIGURES_DIR = ROOT / "figures"
BASELINE_DAYS = {
    date(2026, 12, day).isoformat()
    for day in range(2, 9)
}
BIG_FOUR_HOUSES = {"110", "111", "113", "114"}
OTHER_CATEGORIES = {"Alcohol", "Chili", "Scroll", "Rune / regen"}


def load_liquid_rows():
    rows = []
    with INPUT_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {"date", "house_id", "item_id", "category", "price_gold", "liquid"}
        missing = required - set(reader.fieldnames or ())
        if missing:
            raise ValueError(
                f"{INPUT_PATH} is missing columns: {', '.join(sorted(missing))}"
            )

        for row in reader:
            if row["liquid"].strip().lower() != "true":
                continue
            day = date.fromisoformat(row["date"])
            price = float(row["price_gold"])
            category = (
                "Other"
                if row["category"] in OTHER_CATEGORIES
                else row["category"]
            )
            rows.append(
                {
                    "date": day.isoformat(),
                    "house_id": row["house_id"],
                    "item_id": row["item_id"],
                    "category": category,
                    "price_gold": price,
                }
            )

    return rows


def load_events():
    events = []
    with EVENTS_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {
            "date_utc",
            "event",
        }
        missing = required - set(reader.fieldnames or ())
        if missing:
            raise ValueError(
                f"{EVENTS_PATH} is missing columns: {', '.join(sorted(missing))}"
            )

        for row in reader:
            name = row["event"].strip()
            if "to confirm" in name.lower():
                continue
            events.append(
                (
                    date.fromisoformat(row["date_utc"]),
                    name.split(":", 1)[0].strip(),
                )
            )

    return events


def calculate_category_indices(rows, house_ids=None):
    selected_rows = [
        row
        for row in rows
        if house_ids is None or row["house_id"] in house_ids
    ]

    baseline_prices = defaultdict(list)
    seen_daily_pairs = set()
    for row in selected_rows:
        pair = (row["house_id"], row["item_id"])
        daily_pair = (row["date"],) + pair
        if daily_pair in seen_daily_pairs:
            raise ValueError(
                f"Duplicate daily price row for date/house/item: {daily_pair}"
            )
        seen_daily_pairs.add(daily_pair)
        if row["date"] in BASELINE_DAYS:
            baseline_prices[pair].append(row["price_gold"])

    pair_baselines = {}
    for row in selected_rows:
        pair = (row["house_id"], row["item_id"])
        if pair not in pair_baselines:
            prices = baseline_prices.get(pair)
            if not prices:
                raise ValueError(
                    "Liquid house/item pair has no baseline price: "
                    f"{pair[0]}/{pair[1]}"
                )
            baseline = statistics.mean(prices)
            if baseline <= 0:
                raise ValueError(
                    "Baseline price must be greater than zero for "
                    f"{pair[0]}/{pair[1]}"
                )
            pair_baselines[pair] = baseline

    daily_pair_indices = defaultdict(dict)
    for row in selected_rows:
        pair = (row["house_id"], row["item_id"])
        key = (row["date"], row["category"])
        daily_pair_indices[key][pair] = (
            row["price_gold"] / pair_baselines[pair] * 100
        )

    results = []
    for (day, category), pair_indices in sorted(daily_pair_indices.items()):
        results.append(
            {
                "date": day,
                "category": category,
                "index": statistics.median(pair_indices.values()),
                "n_pairs": len(pair_indices),
            }
        )

    return results


def save_index(results, path):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["date", "category", "index", "n_pairs"],
        )
        writer.writeheader()
        for row in results:
            writer.writerow(
                {
                    **row,
                    "index": f"{row['index']:.6f}",
                }
            )


def save_chart(results, events, path, title):
    by_category = defaultdict(list)
    for row in results:
        by_category[row["category"]].append(row)

    figure, axis = plt.subplots(figsize=(12, 6))
    dates_in_chart = [
        datetime.strptime(row["date"], "%Y-%m-%d")
        for row in results
    ]
    for category in sorted(by_category):
        category_rows = by_category[category]
        dates = [
            datetime.strptime(row["date"], "%Y-%m-%d")
            for row in category_rows
        ]
        indices = [row["index"] for row in category_rows]
        axis.plot(dates, indices, linewidth=1.5, label=category)

    chart_start = min(dates_in_chart).date()
    chart_end = max(dates_in_chart).date()
    for event_date, label in events:
        if chart_start <= event_date <= chart_end:
            axis.axvline(
                event_date,
                color="black",
                linestyle="--",
                linewidth=1,
                label=label,
            )

    axis.axhline(
        100,
        color="gray",
        linestyle=":",
        linewidth=1,
        label="Baseline (100)",
    )
    axis.set_title(title)
    axis.set_xlabel("Date")
    axis.set_ylabel("Price index (baseline = 100)")
    axis.grid(axis="y", alpha=0.25)
    axis.legend(title="Category")
    figure.autofmt_xdate()
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def build_outputs(rows, events, house_ids, csv_name, image_name, title):
    results = calculate_category_indices(rows, house_ids)
    csv_path = OUTPUT_DIR / csv_name
    image_path = FIGURES_DIR / image_name
    save_index(results, csv_path)
    save_chart(results, events, image_path, title)
    print(f"Saved {csv_path.relative_to(ROOT)} ({len(results)} rows)")
    print(f"Saved {image_path.relative_to(ROOT)}")


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_liquid_rows()
    events = load_events()

    build_outputs(
        rows,
        events,
        None,
        "index_by_category.csv",
        "index_by_category.png",
        "Daily Consumable Price Index by Category",
    )
    build_outputs(
        rows,
        events,
        BIG_FOUR_HOUSES,
        "index_by_category_big4.csv",
        "index_by_category_big4.png",
        "Daily Consumable Price Index by Category (Big Four Houses)",
    )


if __name__ == "__main__":
    main()
