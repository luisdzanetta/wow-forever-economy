"""Probe Umbral Market history endpoints without saving any data."""

from datetime import datetime, timezone

import requests

BASE_URL = "https://umbralmarket.com/api/forever/v1/history/13510"
REGION = "us"
HOUSE_ID = 111
PERIODS = ("7d", "30d", "60d", "all")


def find_points(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("history", "data", "points", "results"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    return []


def find_date(point):
    if not isinstance(point, list) or not point:
        return None
    timestamp = point[0]
    if not isinstance(timestamp, (int, float)):
        return None
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def main():
    for period in PERIODS:
        url = BASE_URL
        params = {
            "region": REGION,
            "house": HOUSE_ID,
            "period": period,
        }

        try:
            response = requests.get(url, params=params, timeout=30)
        except requests.RequestException as exc:
            print(f"period={period}: request failed: {exc}")
            continue

        if response.status_code != 200:
            print(f"period={period}: HTTP {response.status_code}, 0 points")
            continue

        try:
            payload = response.json()
        except requests.JSONDecodeError as exc:
            print(f"period={period}: HTTP 200, invalid JSON: {exc}")
            continue

        points = find_points(payload)
        dates = [find_date(point) for point in points]
        dates = [date for date in dates if date is not None]

        first_date = min(dates) if dates else "-"
        last_date = max(dates) if dates else "-"
        fields = payload.get("fields", []) if isinstance(payload, dict) else []

        print(
            f"period={period}: HTTP {response.status_code}, "
            f"{len(points)} points, first={first_date}, last={last_date}, "
            f"fields={fields}"
        )


if __name__ == "__main__":
    main()
