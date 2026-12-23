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


def load_treated_items():
    with TREATED_PATH.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {"item_id", "duration_change"}
        missing = required - set(reader.fieldnames or ())
        if missing:
            raise ValueError(
                f"{TREATED_PATH} is missing columns: {', '.join(sorted(missing))}"
            )
        return {
            int(row["item_id"]): bool(row["duration_change"].strip())
            for row in reader
        }


def load_daily_rows(treated_items):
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
                        TREATED if item_id in treated_items else CONTROL
                    ),
                    "duration_change": treated_items.get(item_id, False),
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
            "duration_change": observations[0]["duration_change"],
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


def bootstrap_diff_in_diff_by_item(treated_records, control_records):
    if not treated_records or not control_records:
        raise ValueError("Both treated and control groups need eligible items")

    treated_by_item = defaultdict(list)
    control_by_item = defaultdict(list)
    for record in treated_records:
        treated_by_item[record["item_id"]].append(record["delta_log"])
    for record in control_records:
        control_by_item[record["item_id"]].append(record["delta_log"])

    estimate = (
        statistics.mean(record["delta_log"] for record in treated_records)
        - statistics.mean(record["delta_log"] for record in control_records)
    )
    randomizer = random.Random(BOOTSTRAP_SEED)
    treated_item_ids = list(treated_by_item)
    control_item_ids = list(control_by_item)
    bootstrap_estimates = []
    for _ in range(BOOTSTRAP_REPLICATES):
        treated_sample = [
            delta
            for item_id in (
                randomizer.choice(treated_item_ids)
                for _ in range(len(treated_item_ids))
            )
            for delta in treated_by_item[item_id]
        ]
        control_sample = [
            delta
            for item_id in (
                randomizer.choice(control_item_ids)
                for _ in range(len(control_item_ids))
            )
            for delta in control_by_item[item_id]
        ]
        bootstrap_estimates.append(
            statistics.mean(treated_sample) - statistics.mean(control_sample)
        )

    confidence_interval = (
        percentile(bootstrap_estimates, 0.025),
        percentile(bootstrap_estimates, 0.975),
    )
    return estimate, confidence_interval


def as_percent_interval(confidence_interval):
    lower, upper = confidence_interval
    return math.expm1(lower) * 100, math.expm1(upper) * 100


def summarize_subgroup(treated_records, control_records):
    estimate = (
        statistics.mean(record["delta_log"] for record in treated_records)
        - statistics.mean(record["delta_log"] for record in control_records)
    )
    _, confidence_interval = bootstrap_diff_in_diff_by_item(
        treated_records,
        control_records,
    )
    return estimate, confidence_interval


def print_summary(
    cohort,
    excluded,
    estimate,
    pair_interval,
    item_interval,
    subgroup_results,
):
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
    print(
        f"Item bootstrap: {BOOTSTRAP_REPLICATES} item-level resamples "
        f"(all pairs per sampled item); seed={BOOTSTRAP_SEED}"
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

    percent_effect = math.expm1(estimate) * 100
    print(f"Diff-in-diff (log points): {estimate:.6f}")
    print(f"exp(DiD) - 1: {percent_effect:.2f}%")
    print("95% bootstrap confidence intervals:")
    print(
        f"{'unit':<8} {'log points':<27} {'percent':<27}"
    )
    for unit, confidence_interval in (
        ("Pair", pair_interval),
        ("Item", item_interval),
    ):
        lower, upper = confidence_interval
        percent_interval = as_percent_interval(confidence_interval)
        print(
            f"{unit:<8} [{lower:.6f}, {upper:.6f}]"
            f"{'':<5}[{percent_interval[0]:.2f}%, "
            f"{percent_interval[1]:.2f}%]"
        )

    print("Duration-change treated subgroups vs. full control:")
    print(
        f"{'subgroup':<23} {'items':>7} {'pairs':>7} "
        f"{'control_items':>14} {'control_pairs':>14} "
        f"{'DiD_log':>10} {'DiD_%':>9} {'95% item CI_%':>24}"
    )
    control_values = groups[CONTROL]
    control_records = [
        value for value in control_values
    ]
    for label, treated_records, subgroup_estimate, confidence_interval in subgroup_results:
        percent_interval = as_percent_interval(confidence_interval)
        n_items = len({value["item_id"] for value in treated_records})
        mean_effect_percent = math.expm1(subgroup_estimate) * 100
        print(
            f"{label:<23} {n_items:>7} {len(treated_records):>7} "
            f"{len({value['item_id'] for value in control_records}):>14} "
            f"{len(control_records):>14} "
            f"{subgroup_estimate:>10.6f} {mean_effect_percent:>8.2f}% "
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
    treated_items = load_treated_items()
    rows = load_daily_rows(treated_items)
    cohort, excluded = build_pair_cohort(rows)
    treated_records = [
        value
        for value in cohort.values()
        if value["group"] == TREATED
    ]
    control_records = [
        value
        for value in cohort.values()
        if value["group"] == CONTROL
    ]
    treated_deltas = [value["delta_log"] for value in treated_records]
    control_deltas = [value["delta_log"] for value in control_records]
    estimate, pair_interval = bootstrap_diff_in_diff(
        treated_deltas, control_deltas
    )
    _, item_interval = bootstrap_diff_in_diff_by_item(
        treated_records, control_records
    )

    subgroup_results = []
    for label, duration_changed in (
        ("Duration change", True),
        ("No duration change", False),
    ):
        subgroup_records = [
            value
            for value in treated_records
            if value["duration_change"] == duration_changed
        ]
        subgroup_estimate, subgroup_interval = summarize_subgroup(
            subgroup_records,
            control_records,
        )
        subgroup_results.append(
            (
                label,
                subgroup_records,
                subgroup_estimate,
                subgroup_interval,
            )
        )

    print_summary(
        cohort,
        excluded,
        estimate,
        pair_interval,
        item_interval,
        subgroup_results,
    )
    save_chart(rows, cohort)


if __name__ == "__main__":
    main()
