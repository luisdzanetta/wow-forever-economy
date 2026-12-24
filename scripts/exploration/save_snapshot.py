import json
import os
from collections import Counter
from datetime import datetime, timezone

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

ruleset, house = 2, 110
r = requests.get(f"{API}/data/wow/ruleset/{ruleset}/auctions/{house}", params=params, headers=headers, timeout=120)
data = r.json()

os.makedirs("data", exist_ok=True)
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M")
path = f"data/ruleset{ruleset}_house{house}_{stamp}.json"
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f)

auctions = data["auctions"]
print(f"salvo em {path}: {len(auctions)} leilões")
print("\nexemplo de um leilão:")
print(auctions[0])

items = Counter(a["item"]["id"] for a in auctions)
print(f"\n{len(items)} itens diferentes. Os 10 mais listados:")
for item_id, n in items.most_common(10):
    print(f"  item {item_id}: {n} leilões")