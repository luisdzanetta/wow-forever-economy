import os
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
headers = {"Authorization": f"Bearer {token}"}
params = {"namespace": NS, "locale": "en_US"}

def test(path):
    r = requests.get(f"{API}{path}", params=params, headers=headers, timeout=60)
    n = len(r.json().get("auctions", [])) if r.status_code == 200 else 0
    print(f"{path:45} HTTP {r.status_code}  {n} auctions")
    if r.status_code == 200 and n == 0:
        print("   ", str(r.json())[:300])

ruleset = 2  # Normal
r = requests.get(f"{API}/data/wow/ruleset/{ruleset}/auctions/", params=params, headers=headers, timeout=60)
houses = r.json()["auctions"]
print(houses[0])  # para ver o formato de um item

for h in houses:
    hid = h.get("id")
    name = h.get("name", "")
    test(f"/data/wow/ruleset/{ruleset}/auctions/{hid}")
    print("    ", name)

print("\n=== commodities ===")
for hid in [112, 115, 118]:
    test(f"/data/wow/ruleset/{ruleset}/auctions/{hid}/commodities")