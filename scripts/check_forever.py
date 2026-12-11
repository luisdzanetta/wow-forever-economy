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

index = requests.get(f"{API}/data/wow/ruleset/index", params=params, headers=headers, timeout=30)
print(f"ruleset index: HTTP {index.status_code}")
print(index.json())

for rid in [1, 2, 3, 15]:
    r = requests.get(f"{API}/data/wow/ruleset/{rid}/auctions", params=params, headers=headers, timeout=60)
    n = len(r.json().get("auctions", [])) if r.status_code == 200 else 0
    print(f"ruleset {rid} auctions: HTTP {r.status_code}, {n} auctions")

c = requests.get(f"{API}/data/wow/auctions/commodities", params=params, headers=headers, timeout=60)
print(f"commodities: HTTP {c.status_code}")