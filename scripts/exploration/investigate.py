"""Investigation: why do the 4 rulesets return the same houses, and where are
stackable items (potions, elixirs, food)? Runs on GitHub Actions too."""

import os
from collections import Counter

import requests
from dotenv import load_dotenv

load_dotenv()
REGION = os.getenv("BNET_REGION", "us")
API = f"https://{REGION}.api.blizzard.com"
NS = f"dynamic-forever-{REGION}"

token = requests.post(
    "https://oauth.battle.net/token",
    data={"grant_type": "client_credentials"},
    auth=(os.environ["BNET_CLIENT_ID"], os.environ["BNET_CLIENT_SECRET"]),
    timeout=30,
).json()["access_token"]
H = {"Authorization": f"Bearer {token}"}
P = {"namespace": NS, "locale": "en_US"}


def get(path):
    return requests.get(f"{API}{path}", params=P, headers=H, timeout=120)


print("=== 1. what each ruleset says about itself ===")
for rid in [1, 2, 3, 15]:
    r = get(f"/data/wow/ruleset/{rid}")
    print(rid, r.status_code, r.json())

print("\n=== 2. auction house index per ruleset (house ids) ===")
for rid in [1, 2, 3, 15]:
    r = get(f"/data/wow/ruleset/{rid}/auctions/")
    ids = [h["id"] for h in r.json().get("auctions", [])] if r.status_code == 200 else []
    print(rid, r.status_code, ids)

print("\n=== 3. house 110: stack sizes ===")
auctions = get("/data/wow/ruleset/2/auctions/110").json().get("auctions", [])
q = Counter(a.get("quantity", 1) for a in auctions)
print(len(auctions), "auctions | most common quantities:", q.most_common(5))

print("\n=== 4. where are the commodities? ===")
for path in [
    "/data/wow/auctions/commodities",
    "/data/wow/ruleset/2/auctions/commodities",
    "/data/wow/ruleset/2/auctions/110/commodities",
    "/data/wow/ruleset/2/auctions/112/commodities",
    "/data/wow/ruleset/1/auctions/112/commodities",
]:
    r = get(path)
    n = len(r.json().get("auctions", [])) if r.status_code == 200 else 0
    print(f"{path:48} HTTP {r.status_code}  {n} auctions")
    if r.status_code == 200 and n == 0:
        print("   ", str(r.json())[:300])

print("\n=== 5. one stackable item: Major Healing Potion (13446) anywhere? ===")
for hid in [110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 123, 124, 125]:
    a = get(f"/data/wow/ruleset/2/auctions/{hid}").json().get("auctions", [])
    hits = [x for x in a if x["item"]["id"] == 13446]
    print(f"house {hid}: {len(a)} auctions, {len(hits)} Major Healing Potion")