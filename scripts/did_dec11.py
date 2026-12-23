"""Estimate the Dec 11 hotfix effect with a pair-level diff-in-diff."""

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
TREATED_PATH = ROOT / "data" / "dec11_treated_items.csv"
OUTPUT_PATH = ROOT / "figures" / "did_dec11.png"
CATEGORIES = {"Flask", "Elixir", "Potion"}
BEFORE_START = date(2026, 12, 9)
BEFORE_END = date(2026, 12, 11)
AFTER_START = date(2026, 12, 12)
AFTER_END = date(2026, 12, 17)
CHART_START = date(2026, 12, 2)
HOTFIX_EVENTS = (
    (date(2026, 12, 12), "Dec 11 hotfix"),
    (date(2026, 12, 18), "Dec 17 hotfix"),
)
BOOTSTRAP_REPLICATES = 1000
BOOTSTRAP_SEED = 20261223
TREATED = "Treated"
CONTROL = "Control"


def load_treated_item_ids():
    with TREATED_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if "item_id" not in (reader.fieldnames or ()):
            raise ValueError(f"{TREATED_PATH} is missing the item_id column")
        return {int(row["item_id"]) for row in reader}


def load_daily_rows(treated_item_ids):
    rows = []
    seen_daily_pairs = set()
    with INPUT_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {
            "date",
            "house_id",
            "item_id",
            "category",
            "price_gold",
            "liquid",
        }
        missing = required - set(reader.fieldnames or ())
        if missing:
            raise ValueError(
                f"{INPUT_PATH} is missing columns: {', '.join(sorted(missing))}"
            )

        for row in reader:
            if row["liquid"].strip().lower() != "true":
                continue
            if row["category"] not in CATEGORIES:
                continue

            day = date.fromisoformat(row["date"])
            item_id = int(row["item_id"])
            pair = (row["house_id"], item_id)
            daily_pair = (day, pair[0], pair[1])
            if daily_pair in seen_daily_pairs:
                raise ValueError(
                    "Duplicate daily price row for date/house/item: "
                    f"{daily_pair}"
                )
            seen_daily_pairs.add(daily_pair)

            price = float(row["price_gold"])
            if price <= 0:
                raise ValueError(
                    f"Price must be greater than zero for {daily_pair}"
                )
            rows.append(
                {
                    "date": day,
                    "house_id": pair[0],
                    "item_id": item_id,
                    "category": row["category"],
                    "group": (
                        TREATED if item_id in treated_item_ids else CONTROL
                    ),
                    "price_gold": price,
                }
            )

    return rows


def build_pair_cohort(rows):
    series_by_pair = defaultdict(list)
    for row in rows:
        pair = (row["house_id"], row["item_id"])
        series_by_pair[pair].append(row)

    cohort = {}
    excluded = {TREATED: 0, CONTROL: 0}
    for pair, observations in series_by_pair.items():
        group = observations[0]["group"]
        before_prices = [
            row["price_gold"]
            for row in observations
            if BEFORE_START <= row["date"] <= BEFORE_END
        ]
        after_prices = [
            row["price_gold"]
            for row in observations
            if AFTER_START <= row["date"] <= AFTER_END
        ]
        if not before_prices or not after_prices:
            excluded[group] += 1
            continue

        before_log_mean = statistics.mean(math.log(price) for price in before_prices)
        after_log_mean = statistics.mean(math.log(price) for price in after_prices)
        cohort[pair] = {
            "group": group,
            "item_id": pair[1],
            "delta_log": after_log_mean - before_log_mean,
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


def bootstrap_diff_in_diff(treated_deltas, control_deltas):
    if not treated_deltas or not control_deltas:
        raise ValueError("Both treated and control groups need eligible pairs")

    estimate = (
        statistics.mean(treated_deltas) - statistics.mean(control_deltas)
    )
    randomizer = random.Random(BOOTSTRAP_SEED)
    bootstrap_estimates = []
    for _ in range(BOOTSTRAP_REPLICATES):
        treated_sample = [
            randomizer.choice(treated_deltas)
            for _ in range(len(treated_deltas))
        ]
        control_sample = [
            randomizer.choice(control_deltas)
            for _ in range(len(control_deltas))
        ]
        bootstrap_estimates.append(
            statistics.mean(treated_sample) - statistics.mean(control_sample)
        )

    confidence_interval = (
        percentile(bootstrap_estimates, 0.025),
        percentile(bootstrap_estimates, 0.975),
    )
    return estimate, confidence_interval


def print_summary(cohort, excluded, estimate, confidence_interval):
    groups = {
        TREATED: [
            value for value in cohort.values() if value["group"] == TREATED
        ],
        CONTROL: [
            value for value in cohort.values() if value["group"] == CONTROL
        ],
    }

    print(f"Before window: {BEFORE_START} to {BEFORE_END}")
    print(f"After window:  {AFTER_START} to {AFTER_END}")
    print(
        f"Bootstrap: {BOOTSTRAP_REPLICATES} pair-level resamples; "
        f"seed={BOOTSTRAP_SEED}"
    )
    print(f"{'group':<10} {'n_pairs':>8} {'n_items':>8} {'mean_delta_log':>16}")
    for group, values in groups.items():
        mean_delta = statistics.mean(value["delta_log"] for value in values)
        n_items = len({value["item_id"] for value in values})
        print(
            f"{group:<10} {len(values):>8} {n_items:>8} "
            f"{mean_delta:>16.6f}"
        )
        if excluded[group]:
            print(f"  Excluded pairs without both windows: {excluded[group]}")

    lower, upper = confidence_interval
    percent_effect = math.expm1(estimate) * 100
    percent_interval = (math.expm1(lower) * 100, math.expm1(upper) * 100)
    print(f"Diff-in-diff (log points): {estimate:.6f}")
    print(f"95% bootstrap CI (log points): [{lower:.6f}, {upper:.6f}]")
    print(f"exp(DiD) - 1: {percent_effect:.2f}%")
    print(
        "95% bootstrap CI (percent): "
        f"[{percent_interval[0]:.2f}%, {percent_interval[1]:.2f}%]"
    )


def save_chart(rows, cohort):
    baseline_by_pair = {
        pair: value["baseline_price"]
        for pair, value in cohort.items()
    }
    group_by_pair = {
        pair: value["group"]
        for pair, value in cohort.items()
    }
    daily_normalized_prices = defaultdict(list)
    for row in rows:
        if row["date"] < CHART_START:
            continue
        pair = (row["house_id"], row["item_id"])
        if pair not in cohort:
            continue
        key = (row["date"], group_by_pair[pair])
        daily_normalized_prices[key].append(
            row["price_gold"] / baseline_by_pair[pair] * 100
        )

    daily_medians = defaultdict(list)
    for (day, group), values in sorted(daily_normalized_prices.items()):
        daily_medians[group].append(
            (day, statistics.median(values))
        )

    figure, axis = plt.subplots(figsize=(11, 6))
    for group in (TREATED, CONTROL):
        points = daily_medians[group]
        axis.plot(
            [datetime.combine(day, datetime.min.time()) for day, _ in points],
            [value for _, value in points],
            linewidth=1.8,
            label=group,
        )

    for event_date, label in HOTFIX_EVENTS:
        axis.axvline(
            event_date,
            color="black",
            linestyle="--",
            linewidth=1,
            label=label,
        )

    latest_day = max(row["date"] for row in rows)
    axis.set_xlim(CHART_START, latest_day)
    axis.set_title("Dec 11 Hotfix: Treated vs. Control Consumables")
    axis.set_xlabel("Date")
    axis.set_ylabel("Median normalized price (pre-hotfix average = 100)")
    axis.grid(axis="y", alpha=0.25)
    axis.legend(title="Group / event")
    figure.autofmt_xdate()
    figure.tight_layout()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(OUTPUT_PATH, dpi=150)
    plt.close(figure)
    print(f"Saved {OUTPUT_PATH.relative_to(ROOT)}")


def main():
    treated_item_ids = load_treated_item_ids()
    rows = load_daily_rows(treated_item_ids)
    cohort, excluded = build_pair_cohort(rows)
    treated_deltas = [
        value["delta_log"]
        for value in cohort.values()
        if value["group"] == TREATED
    ]
    control_deltas = [
        value["delta_log"]
        for value in cohort.values()
        if value["group"] == CONTROL
    ]
    estimate, confidence_interval = bootstrap_diff_in_diff(
        treated_deltas,
        control_deltas,
    )
    print_summary(cohort, excluded, estimate, confidence_interval)
    save_chart(rows, cohort)


if __name__ == "__main__":
    main()
