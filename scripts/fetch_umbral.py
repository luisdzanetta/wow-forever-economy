"""Accumulate daily and hourly Umbral Market history for the active basket."""

import csv
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import requests

from collect import load_basket


ROOT = Path(__file__).resolve().parent.parent
API_URL = "https://umbralmarket.com/api/forever/v1/history"
REGION = "us"
OUTPUT_FIELDS = [
    "ts",
    "house_id",
    "item_id",
    "minp",
    "med",
    "mkt",
    "qty",
    "fetched_at",
]
SOURCE_FIELDS = ("ts", "minp", "med", "mkt", "qty")
REQUESTS_PER_MINUTE = 200
RATE_WINDOW_SECONDS = 60
REQUEST_TIMEOUT_SECONDS = 30


class RequestRateLimiter:
    def __init__(self):
        self.request_times = deque()

    def wait(self):
        while True:
            now = time.monotonic()
            while (
                self.request_times
                and now - self.request_times[0] >= RATE_WINDOW_SECONDS
            ):
                self.request_times.popleft()

            if len(self.request_times) < REQUESTS_PER_MINUTE:
                break

            delay = RATE_WINDOW_SECONDS - (now - self.request_times[0])
            time.sleep(max(delay, 0.001))
        self.request_times.append(time.monotonic())


def load_active_houses():
    houses_path = ROOT / "houses.csv"
    with houses_path.open("r", newline="", encoding="utf-8") as file:
        return [
            int(row["house_id"])
            for row in csv.DictReader(file)
            if row["ruleset"].strip().lower() != "reserved"
        ]


def load_existing_keys(path):
    keys = set()
    if not path.exists():
        return keys

    with path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != OUTPUT_FIELDS:
            raise ValueError(f"Unexpected columns in {path}")
        for row in reader:
            keys.add((row["ts"], row["house_id"], row["item_id"]))
    return keys


def timestamp_utc(value):
    return datetime.fromtimestamp(float(value), tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def append_history(response, house_id, item_id, fetched_at, writer, known_keys):
    payload = response.json()
    fields = payload.get("fields")
    points = payload.get("points")
    if not isinstance(fields, list) or not isinstance(points, list):
        raise ValueError(
            f"Unexpected history response for item {item_id}, house {house_id}"
        )

    if any(field not in fields for field in SOURCE_FIELDS):
        raise ValueError(
            f"Missing history fields for item {item_id}, house {house_id}"
        )

    indexes = {field: fields.index(field) for field in SOURCE_FIELDS}
    added = 0
    for point in points:
        values = {field: point[index] for field, index in indexes.items()}
        row_ts = timestamp_utc(values["ts"])
        key = (row_ts, str(house_id), str(item_id))
        if key in known_keys:
            continue

        writer.writerow(
            {
                "ts": row_ts,
                "house_id": house_id,
                "item_id": item_id,
                "minp": values["minp"],
                "med": values["med"],
                "mkt": values["mkt"],
                "qty": values["qty"],
                "fetched_at": fetched_at,
            }
        )
        known_keys.add(key)
        added += 1
    return added


def main():
    item_ids = sorted(load_basket())
    house_ids = load_active_houses()
    data_dir = ROOT / "data" / "umbral"
    data_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "daily": (data_dir / "daily.csv", "30d"),
        "hourly": (data_dir / "hourly.csv", "7d"),
    }
    known_keys = {
        name: load_existing_keys(path)
        for name, (path, _) in outputs.items()
    }
    missing = {name: [] for name in outputs}
    added_rows = {name: 0 for name in outputs}
    limiter = RequestRateLimiter()

    with (
        outputs["daily"][0].open("a", newline="", encoding="utf-8") as daily_file,
        outputs["hourly"][0].open("a", newline="", encoding="utf-8") as hourly_file,
    ):
        writers = {
            "daily": csv.DictWriter(daily_file, fieldnames=OUTPUT_FIELDS),
            "hourly": csv.DictWriter(hourly_file, fieldnames=OUTPUT_FIELDS),
        }
        for name, (path, _) in outputs.items():
            if not path.exists() or path.stat().st_size == 0:
                writers[name].writeheader()

        total_requests = len(item_ids) * len(house_ids) * len(outputs)
        request_number = 0
        for house_id in house_ids:
            for item_id in item_ids:
                for name, (_, period) in outputs.items():
                    limiter.wait()
                    response = requests.get(
                        f"{API_URL}/{item_id}",
                        params={
                            "region": REGION,
                            "house": house_id,
                            "period": period,
                        },
                        timeout=REQUEST_TIMEOUT_SECONDS,
                    )
                    request_number += 1

                    if response.status_code == 404:
                        missing[name].append((item_id, house_id))
                    else:
                        response.raise_for_status()
                        fetched_at = datetime.now(timezone.utc).strftime(
                            "%Y-%m-%dT%H:%M:%SZ"
                        )
                        added_rows[name] += append_history(
                            response,
                            house_id,
                            item_id,
                            fetched_at,
                            writers[name],
                            known_keys[name],
                        )
                        if name == "daily":
                            daily_file.flush()
                        else:
                            hourly_file.flush()

                    if request_number % 100 == 0:
                        print(f"Processed {request_number}/{total_requests} requests")

    print(f"Items: {len(item_ids)}; active houses: {len(house_ids)}")
    for name in outputs:
        print(f"{name}: added {added_rows[name]} new rows")
        if missing[name]:
            print(f"{name}: 404 for item/house pairs:")
            for item_id, house_id in missing[name]:
                print(f"  item_id={item_id}, house_id={house_id}")
        else:
            print(f"{name}: no 404 responses")


if __name__ == "__main__":
    main()
