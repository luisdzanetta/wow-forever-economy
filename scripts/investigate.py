import json, os, glob
from collections import Counter
import requests
from dotenv import load_dotenv

load_dotenv()
REGION = os.getenv("BNET_REGION", "us")
API = f"https://{REGION}.api.blizzard.com"
NS = f"dynamic-forever-{REGION}"
token = requests.post("https://oauth.battle.net/token", data={"grant_type": "client_credentials"},
    auth=(os.environ["BNET_CLIENT_ID"], os.environ["BNET_CLIENT_SECRET"]), timeout=30).json()["access_token"]
H = {"Authorization": f"Bearer {token}"}
P = {"namespace": NS, "locale": "en_US"}

print("=== 1. o que cada ruleset diz de si ===")
for rid in [1, 2, 3, 15]:
    r = requests.get(f"{API}/data/wow/ruleset/{rid}", params=P, headers=H, timeout=30).json()
    print(rid, r.get("name"), r.get("auctions"))

print("\n=== 2. snapshot salvo: existe leilão com quantidade > 1? ===")
snap = sorted(glob.glob("data/ruleset*_house*.json"))[-1]
auctions = json.load(open(snap))["auctions"]
q = Counter(a.get("quantity", 1) for a in auctions)
print(snap, "| quantidades mais comuns:", q.most_common(5))

print("\n=== 3. onde estão as commodities? ===")
for path in ["/data/wow/auctions/commodities",
             "/data/wow/ruleset/2/auctions/commodities",
             "/data/wow/ruleset/2/auctions/110/commodities",
             "/data/wow/ruleset/2/auctions/112/commodities"]:
    r = requests.get(f"{API}{path}", params=P, headers=H, timeout=120)
    n = len(r.json().get("auctions", [])) if r.status_code == 200 else 0
    print(f"{path:45} HTTP {r.status_code}  {n} auctions")