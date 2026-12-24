import os
import requests
from dotenv import load_dotenv

load_dotenv()
REGION = os.getenv("BNET_REGION", "us")
API = f"https://{REGION}.api.blizzard.com"

token = requests.post(
    "https://oauth.battle.net/token",
    data={"grant_type": "client_credentials"},
    auth=(os.environ["BNET_CLIENT_ID"], os.environ["BNET_CLIENT_SECRET"]),
    timeout=30,
).json()["access_token"]

for ns in [f"dynamic-classic-{REGION}", f"dynamic-classic1x-{REGION}"]:
    print(f"\n=== {ns} ===")
    params = {"namespace": ns, "locale": "en_US"}
    headers = {"Authorization": f"Bearer {token}"}
    index = requests.get(f"{API}/data/wow/connected-realm/index", params=params, headers=headers, timeout=30).json()
    for item in index["connected_realms"]:
        cr = requests.get(item["href"], params={"locale": "en_US"}, headers=headers, timeout=30).json()
        names = ", ".join(r["name"] for r in cr.get("realms", []))
        category = cr["realms"][0].get("category", "") if cr.get("realms") else ""
        print(f"{cr['id']:>6}  {category:<15} {names}")