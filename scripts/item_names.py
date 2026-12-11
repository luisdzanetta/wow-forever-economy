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
headers = {"Authorization": f"Bearer {token}"}
params = {"namespace": f"static-forever-{REGION}", "locale": "en_US"}

ids = [20750, 20747, 11287, 11288, 11128, 10051, 20746, 16112, 6338, 211786]
for item_id in ids:
    r = requests.get(f"{API}/data/wow/item/{item_id}", params=params, headers=headers, timeout=30)
    if r.status_code != 200:
        print(f"{item_id}: HTTP {r.status_code}")
        continue
    it = r.json()
    print(f"{item_id:>7}  {it['name']:<35} {it['item_class']['name']} / {it['item_subclass']['name']}")