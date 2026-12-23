"""Analyze the Dec 17 herb hotfix and input price/quantity changes."""

import csv
import math
import random
import statistics
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent.parent
INPUT_PATH = ROOT / "data" / "processed" / "daily_prices.csv"
EVENTS_PATH = ROOT / "data" / "events.csv"
INPUT_CHART_PATH = ROOT / "figures" / "inputs_dec17.png"
DID_CHART_PATH = ROOT / "figures" / "did_dec17.png"
INPUT_CATEGORY = "Input"
HERBAL_CATEGORIES = {"Flask", "Elixir", "Potion"}
NON_HERBAL_CATEGORIES = {"Explosive", "Oil / stone", "Food"}
BEFORE_START = date(2026, 12, 13)
BEFORE_END = date(2026, 12, 17)
AFTER_START = date(2026, 12, 19)
AFTER_END = date(2026, 12, 22)
CHART_START = date(2026, 12, 2)
EVENTS = (
    (date(2026, 12, 12), "Dec 11 hotfix"),
    (date(2026, 12, 18), "Dec 17 hotfix"),
)
BOOTSTRAP_REPLICATES = 1000
BOOTSTRAP_SEED = 20261223
HERBAL = "Herbal"
NON_HERBAL = "Non-herbal"


def load_daily_rows():
    rows = []
    seen_daily_pairs = set()
    required = {
        "date",
        "house_id",
        "item_id",
        "item_name",
        "category",
        "price_gold",
        "qty",
        "liquid",
    }
    with INPUT_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        missing = required - set(reader.fieldnames or ())
        if missing:
            raise ValueError(
                f"{INPUT_PATH} is missing columns: {', '.join(sorted(missing))}"
            )

        for source_row in reader:
            if source_row["liquid"].strip().lower() != "true":
                continue
            category = source_row["category"]
            if (
                category != INPUT_CATEGORY
                and category not in HERBAL_CATEGORIES
                and category not in NON_HERBAL_CATEGORIES
            ):
                continue

            day = date.fromisoformat(source_row["date"])
            item_id = int(source_row["item_id"])
            house_id = source_row["house_id"]
            daily_pair = (day, house_id, item_id)
            if daily_pair in seen_daily_pairs:
                raise ValueError(
                    "Duplicate daily price row for date/house/item: "
                    f"{daily_pair}"
                )
            seen_daily_pairs.add(daily_pair)

            price = float(source_row["price_gold"])
            quantity = float(source_row["qty"])
            if price <= 0:
                raise ValueError(
                    f"Price must be greater than zero for {daily_pair}"
                )
            if category in HERBAL_CATEGORIES:
                group = HERBAL
            elif category in NON_HERBAL_CATEGORIES:
                group = NON_HERBAL
            else:
                group = ""
            rows.append(
                {
                    "date": day,
                    "house_id": house_id,
                    "item_id": item_id,
                    "item_name": source_row["item_name"],
                    "category": category,
                    "group": group,
                    "price_gold": price,
                    "qty": quantity,
                }
            )

    return rows


def load_events():
    events = []
    with EVENTS_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {"date_utc", "event"}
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


def percent_change(before, after):
    if before == 0:
        return None
    return (after / before - 1) * 100


def build_input_summaries(rows):
    series_by_pair = defaultdict(list)
    item_names = {}
    for row in rows:
        if row["category"] != INPUT_CATEGORY:
            continue
        pair = (row["house_id"], row["item_id"])
        series_by_pair[pair].append(row)
        item_names[row["item_id"]] = row["item_name"]

    item_values = defaultdict(lambda: {"before": [], "after": []})
    for (_, item_id), observations in series_by_pair.items():
        before = [
            row for row in observations
            if BEFORE_START <= row["date"] <= BEFORE_END
        ]
        after = [
            row for row in observations
            if AFTER_START <= row["date"] <= AFTER_END
        ]
        if not before or not after:
            continue
        item_values[item_id]["before"].append(
            {
                "price": statistics.median(row["price_gold"] for row in before),
                "qty": statistics.median(row["qty"] for row in before),
            }
        )
        item_values[item_id]["after"].append(
            {
                "price": statistics.median(row["price_gold"] for row in after),
                "qty": statistics.median(row["qty"] for row in after),
            }
        )

    summaries = []
    for item_id, windows in item_values.items():
        if not windows["before"] or len(windows["before"]) != len(windows["after"]):
            continue
        before_price = statistics.median(
            pair["price"] for pair in windows["before"]
        )
        after_price = statistics.median(
            pair["price"] for pair in windows["after"]
        )
        before_qty = statistics.median(pair["qty"] for pair in windows["before"])
        after_qty = statistics.median(pair["qty"] for pair in windows["after"])
        summaries.append(
            {
                "item_id": item_id,
                "item_name": item_names[item_id],
                "n_pairs": len(windows["before"]),
                "before_price": before_price,
                "after_price": after_price,
                "price_change": percent_change(before_price, after_price),
                "before_qty": before_qty,
                "after_qty": after_qty,
                "qty_change": percent_change(before_qty, after_qty),
            }
        )

    return sorted(summaries, key=lambda row: row["item_name"].lower())


def format_percent(value):
    return "n/a" if value is None else f"{value:+.2f}%"


def print_input_summaries(summaries):
    print(f"Input comparison: {BEFORE_START} to {BEFORE_END} vs. "
          f"{AFTER_START} to {AFTER_END}")
    print(
        f"{'item_name':<30} {'pairs':>5} "
        f"{'price_before':>13} {'price_after':>12} {'price_change':>13} "
        f"{'qty_before':>12} {'qty_after':>11} {'qty_change':>12}"
    )
    for row in summaries:
        print(
            f"{row['item_name']:<30} {row['n_pairs']:>5} "
            f"{row['before_price']:>13.6f} {row['after_price']:>12.6f} "
            f"{format_percent(row['price_change']):>13} "
            f"{row['before_qty']:>12.2f} {row['after_qty']:>11.2f} "
            f"{format_percent(row['qty_change']):>12}"
        )


def save_input_chart(rows, events):
    daily_prices = defaultdict(list)
    for row in rows:
        if (
            row["category"] == INPUT_CATEGORY
            and row["date"] >= CHART_START
        ):
            daily_prices[(row["date"], row["item_id"], row["item_name"])].append(
                row["price_gold"]
            )

    series = defaultdict(list)
    for (day, item_id, item_name), prices in sorted(daily_prices.items()):
        series[(item_id, item_name)].append(
            (day, statistics.median(prices))
        )

    figure, axis = plt.subplots(figsize=(11, 6))
    for (_, item_name), points in sorted(
        series.items(),
        key=lambda item: item[0][1].lower(),
    ):
        axis.plot(
            [datetime.combine(day, datetime.min.time()) for day, _ in points],
            [price for _, price in points],
            linewidth=1.6,
            label=item_name,
        )

    last_day = max(row["date"] for row in rows)
    for event_date, label in events:
        if CHART_START <= event_date <= last_day:
            axis.axvline(
                event_date,
                color="black",
                linestyle="--",
                linewidth=1,
                label=label,
            )

    axis.set_xlim(CHART_START, last_day)
    axis.set_title("Daily Median Price of Consumable Inputs")
    axis.set_xlabel("Date")
    axis.set_ylabel("Median price (gold)")
    axis.grid(axis="y", alpha=0.25)
    axis.legend(title="Input / event")
    figure.autofmt_xdate()
    figure.tight_layout()
    INPUT_CHART_PATH.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(INPUT_CHART_PATH, dpi=150)
    plt.close(figure)
    print(f"Saved {INPUT_CHART_PATH.relative_to(ROOT)}")


def build_did_cohort(rows):
    series_by_pair = defaultdict(list)
    for row in rows:
        if row["group"]:
            series_by_pair[(row["house_id"], row["item_id"])].append(row)

    cohort = {}
    excluded = {HERBAL: 0, NON_HERBAL: 0}
    for pair, observations in series_by_pair.items():
        group = observations[0]["group"]
        before_prices = [
            row["price_gold"] for row in observations
            if BEFORE_START <= row["date"] <= BEFORE_END
        ]
        after_prices = [
            row["price_gold"] for row in observations
            if AFTER_START <= row["date"] <= AFTER_END
        ]
        if not before_prices or not after_prices:
            excluded[group] += 1
            continue

        cohort[pair] = {
            "group": group,
            "item_id": pair[1],
            "delta_log": (
                statistics.mean(math.log(price) for price in after_prices)
                - statistics.mean(math.log(price) for price in before_prices)
            ),
            "baseline_price": statistics.mean(before_prices),
        }

    return cohort, excluded


def percentile(values, probability):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("Cannot calculate a percentile of an empty list")
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def bootstrap_did_by_item(herbal_records, non_herbal_records):
    if not herbal_records or not non_herbal_records:
        raise ValueError("Both DiD groups need eligible pairs")

    records_by_group_and_item = {
        HERBAL: defaultdict(list),
        NON_HERBAL: defaultdict(list),
    }
    for record in herbal_records:
        records_by_group_and_item[HERBAL][record["item_id"]].append(
            record["delta_log"]
        )
    for record in non_herbal_records:
        records_by_group_and_item[NON_HERBAL][record["item_id"]].append(
            record["delta_log"]
        )

    group_item_ids = {
        group: list(item_values)
        for group, item_values in records_by_group_and_item.items()
    }
    randomizer = random.Random(BOOTSTRAP_SEED)
    estimates = []
    for _ in range(BOOTSTRAP_REPLICATES):
        resampled = {}
        for group in (HERBAL, NON_HERBAL):
            item_values = records_by_group_and_item[group]
            resampled[group] = [
                delta
                for item_id in (
                    randomizer.choice(group_item_ids[group])
                    for _ in range(len(group_item_ids[group]))
                )
                for delta in item_values[item_id]
            ]
        estimates.append(
            statistics.mean(resampled[HERBAL])
            - statistics.mean(resampled[NON_HERBAL])
        )

    return (
        percentile(estimates, 0.025),
        percentile(estimates, 0.975),
    )


def print_did_summary(cohort, excluded, confidence_interval):
    groups = {
        group: [
            value for value in cohort.values()
            if value["group"] == group
        ]
        for group in (HERBAL, NON_HERBAL)
    }
    print(f"Diff-in-diff before: {BEFORE_START} to {BEFORE_END}")
    print(f"Diff-in-diff after:  {AFTER_START} to {AFTER_END}")
    print(
        f"Bootstrap: {BOOTSTRAP_REPLICATES} item-level resamples; "
        f"seed={BOOTSTRAP_SEED}"
    )
    print(f"{'group':<13} {'n_pairs':>8} {'n_items':>8} {'mean_delta_log':>16}")
    for group, records in groups.items():
        n_items = len({record["item_id"] for record in records})
        mean_delta = statistics.mean(record["delta_log"] for record in records)
        print(
            f"{group:<13} {len(records):>8} {n_items:>8} "
            f"{mean_delta:>16.6f}"
        )
        if excluded[group]:
            print(f"  Excluded pairs without both windows: {excluded[group]}")

    estimate = (
        statistics.mean(record["delta_log"] for record in groups[HERBAL])
        - statistics.mean(
            record["delta_log"] for record in groups[NON_HERBAL]
        )
    )
    percent_effect = math.expm1(estimate) * 100
    percent_interval = (
        math.expm1(confidence_interval[0]) * 100,
        math.expm1(confidence_interval[1]) * 100,
    )
    print(f"Diff-in-diff (log points): {estimate:.6f}")
    print(f"exp(DiD) - 1: {percent_effect:.2f}%")
    print(
        "95% item-bootstrap CI (log points): "
        f"[{confidence_interval[0]:.6f}, {confidence_interval[1]:.6f}]"
    )
    print(
        "95% item-bootstrap CI (percent): "
        f"[{percent_interval[0]:.2f}%, {percent_interval[1]:.2f}%]"
    )


def save_did_chart(rows, cohort):
    normalized_prices = defaultdict(list)
    for row in rows:
        if row["date"] < CHART_START:
            continue
        pair = (row["house_id"], row["item_id"])
        if pair not in cohort:
            continue
        key = (row["date"], cohort[pair]["group"])
        normalized_prices[key].append(
            row["price_gold"] / cohort[pair]["baseline_price"] * 100
        )

    daily_medians = defaultdict(list)
    for (day, group), values in sorted(normalized_prices.items()):
        daily_medians[group].append((day, statistics.median(values)))

    figure, axis = plt.subplots(figsize=(11, 6))
    for group in (HERBAL, NON_HERBAL):
        points = daily_medians[group]
        axis.plot(
            [datetime.combine(day, datetime.min.time()) for day, _ in points],
            [value for _, value in points],
            linewidth=1.8,
            label=group,
        )

    latest_day = max(row["date"] for row in rows)
    for event_date, label in EVENTS:
        if CHART_START <= event_date <= latest_day:
            axis.axvline(
                event_date,
                color="black",
                linestyle="--",
                linewidth=1,
                label=label,
            )
    axis.set_xlim(CHART_START, latest_day)
    axis.set_title("Dec 17 Herb Hotfix: Herbal vs. Non-herbal Consumables")
    axis.set_xlabel("Date")
    axis.set_ylabel("Median normalized price (pre-hotfix average = 100)")
    axis.grid(axis="y", alpha=0.25)
    axis.legend(title="Group / event")
    figure.autofmt_xdate()
    figure.tight_layout()
    DID_CHART_PATH.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(DID_CHART_PATH, dpi=150)
    plt.close(figure)
    print(f"Saved {DID_CHART_PATH.relative_to(ROOT)}")


def main():
    rows = load_daily_rows()
    events = load_events()
    input_summaries = build_input_summaries(rows)
    print_input_summaries(input_summaries)
    save_input_chart(rows, events)

    cohort, excluded = build_did_cohort(rows)
    herbal_records = [
        value for value in cohort.values() if value["group"] == HERBAL
    ]
    non_herbal_records = [
        value for value in cohort.values() if value["group"] == NON_HERBAL
    ]
    confidence_interval = bootstrap_did_by_item(
        herbal_records,
        non_herbal_records,
    )
    print_did_summary(cohort, excluded, confidence_interval)
    save_did_chart(rows, cohort)


if __name__ == "__main__":
    main()
