"""Step 1: does the Blizzard API expose WoW: Forever auction house data?

The namespace for Forever is not documented yet, so this script tries a few
candidates. For each one it:
  1. lists the connected realms
  2. opens the auction house index of the first realm
  3. tries to download the auctions themselves

Run it, then read the summary at the end.
"""

import os

import requests
from dotenv import load_dotenv

load_dotenv()

REGION = os.getenv("BNET_REGION", "us")
API = f"https://{REGION}.api.blizzard.com"

# Guesses. "forever" is the likely one; the classic ones are here for comparison.
CANDIDATE_NAMESPACES = [
    f"dynamic-forever-{REGION}",
    f"dynamic-classicplus-{REGION}",
    f"dynamic-classic-{REGION}",
    f"dynamic-classic1x-{REGION}",
]


def get_token() -> str:
    resp = requests.post(
        "https://oauth.battle.net/token",
        data={"grant_type": "client_credentials"},
        auth=(os.environ["BNET_CLIENT_ID"], os.environ["BNET_CLIENT_SECRET"]),
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def call(path: str, namespace: str, token: str) -> requests.Response:
    return requests.get(
        f"{API}{path}",
        params={"namespace": namespace, "locale": "en_US"},
        headers={"Authorization": f"Bearer {token}"},
        timeout=60,
    )


def check(namespace: str, token: str) -> str:
    print(f"\n=== {namespace} ===")

    realms = call("/data/wow/connected-realm/index", namespace, token)
    print(f"connected realms: HTTP {realms.status_code}")
    if realms.status_code != 200:
        return "namespace not found"

    hrefs = realms.json().get("connected_realms", [])
    print(f"  {len(hrefs)} connected realm(s)")
    if not hrefs:
        return "no realms"

    realm_id = hrefs[0]["href"].split("/connected-realm/")[1].split("?")[0]
    print(f"  testing realm id {realm_id}")

    index = call(f"/data/wow/connected-realm/{realm_id}/auctions/index", namespace, token)
    print(f"auction house index: HTTP {index.status_code}")
    house_ids = []
    if index.status_code == 200:
        house_ids = [h["id"] for h in index.json().get("auctions", [])]
        print(f"  auction houses: {house_ids}")

    # Try the plain endpoint, then each auction house id.
    paths = [f"/data/wow/connected-realm/{realm_id}/auctions"]
    paths += [f"/data/wow/connected-realm/{realm_id}/auctions/{h}" for h in house_ids]
    for path in paths:
        resp = call(path, namespace, token)
        count = len(resp.json().get("auctions", [])) if resp.status_code == 200 else 0
        print(f"{path}: HTTP {resp.status_code}, {count} auctions")
        if count > 0:
            return f"AUCTIONS AVAILABLE ({count} on realm {realm_id})"

    return "realms found, but no auction data"


def main() -> None:
    token = get_token()
    results = {ns: check(ns, token) for ns in CANDIDATE_NAMESPACES}

    print("\n=== Summary ===")
    for ns, result in results.items():
        print(f"{ns:35} {result}")


if __name__ == "__main__":
    main()
