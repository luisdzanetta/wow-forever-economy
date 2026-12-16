# Project handover: WoW: Forever consumables economy

Read this before helping in this repository.

## Who I am and how to work with me

- Luis, Senior Data/Business Analyst (A/B testing, product analytics, SQL on BigQuery, Looker Studio; PhD in consumer behavior). Playing WoW since 2006.
- This is my first portfolio project. The goal is a data analyst role at Blizzard.
- **Reply in Portuguese (pt-BR).** Code, commits, file contents and anything published stay in English.
- **I need to understand every change.** AI moving faster than I can absorb is my main problem. So:
  - One task at a time. Explain what you will do and why before editing.
  - Keep changes small. Show the diff and say what each part does.
  - Prefer giving me the command to run over running long chains yourself.
  - When there is a choice, give me the options and let me decide. The analysis decisions are mine: I will defend them in interviews.
- Environment: Windows, PowerShell, VS Code, Python 3.12 in `.venv`. Run scripts with `.venv\Scripts\python scripts\<name>.py`.

## The question

How do consumable prices in a brand-new WoW economy react when raids open, and how long is the tail?

- WoW: Forever launched on Nov 4, 2026 with an empty economy (level cap 60, "Classic+").
- Three raids opened together on **Dec 9, 2026**: Onyxia's Lair, Hyjal Summit (new) and The Barrow Deeps (new).
- Design chosen: **before vs after Dec 9, plus the long tail** (how fast prices settle). Raids can't be separated by date, so raid-specific effects are read by comparing items:
  - Onyxia asks for fire resistance: Greater Fire Protection Potion vs the other protection potions (control group).
  - Natural flasks only work on Mount Hyjal, in Hyjal Summit and in the Barrow Deeps; classic flasks are better in Onyxia.
  - Flasks last 2 h and survive death; elixirs (30 min or 1 h) and potions are lost or spent on wipes. Expectation: early progression raises potions and elixirs more than flasks.
- My prediction, written before the data: consumable prices go up when the raids open.

## Data sources

### Blizzard Game Data API (our own collection)

Undocumented for Forever; everything below was found by testing (Dec 11, 2026).

- Namespaces: `dynamic-forever-us`, `static-forever-us`, `profile-forever-us`. OAuth client credentials at `https://oauth.battle.net/token`.
- There are no realms (`/connected-realm/index` returns 404). Rulesets instead: `/data/wow/ruleset/index` → ids 1 PvP, 2 Normal (PvE), 3 Roleplay, 15 Roleplay PvP.
- `/data/wow/ruleset/{id}/auctions/` (trailing slash required) lists the auction houses. **Every ruleset returns the same 15 house ids**, so houses are listed once.
- `/data/wow/ruleset/2/auctions/{house}` holds only items that don't stack (quantity always 1), priced with `buyout` (copper).
- `/data/wow/ruleset/2/auctions/{house}/commodities` holds stackable items (potions, elixirs, food, herbs), priced with `unit_price` (copper).
- `/data/wow/auctions/commodities` (the retail route) returns 404.
- The API refreshes about once an hour: two calls minutes apart return the same data.
- Item names and classes: `/data/wow/item/{id}` with `static-forever-us`. The API's item class is not a reliable way to find consumables (Lesser Mana Oil is "Trade Goods").

### Umbral Market (history before our collection started)

- Free API: `https://umbralmarket.com/api/forever/v1/...` (`/houses`, `/item/{id}`, `/history/{id}?region=us&house=111&period=7d`, `/history?region=us&house=111`). No key; 200 requests per minute.
- **Attribution is required** wherever their prices are shown: a visible link "Data by Umbral Market" to https://umbralmarket.com/forever.
- To do: confirm their daily history goes back before Dec 9 and covers the basket. Our own collection then validates their numbers where both overlap.

## House map (`houses.csv`)

| Ruleset | Alliance | Horde | Blackwater |
|---|---|---|---|
| PvP | 110 | 113 | 116 |
| PvE (Normal) — Luis plays here | 111 | 114 | 117 |
| Reserved, empty (probably Hardcore, not open yet) | 112 | 115 | 118 |
| Roleplay | 119 | 120 | 121 |
| Roleplay PvP | 123 | 124 | 125 |

Source: Umbral Market `/houses`, which marks it `confirmed: false`. To do: Luis checks one price in game (PvE) and sets `confirmed` to true for that house.

## Repository

| Path | What it is |
|---|---|
| `basket.md` | The consumables basket: 152 active items with Blizzard item ids, curated from 4 guides (Wowhead, Method.gg, Conquest Capped, one more). Rows with Status starting with `drop` are skipped (bind on pickup: Juju, Blasted Lands buffs, Kreeg's Stout). Includes demand drivers per category and known confounders. |
| `houses.csv` | Dimension table: house_id → ruleset, faction. |
| `scripts/collect.py` | Hourly collector. Skips if a snapshot from the last 40 minutes exists. Writes `data/snapshots/YYYY-MM-DD.csv`. |
| `scripts/quick_look.py` | Snapshots per day and median daily price of 8 items. |
| `scripts/investigate.py` | API exploration (rulesets, houses, commodities). |
| `scripts/check_*.py`, `item_names.py`, `list_realms.py`, `save_snapshot.py` | Early exploration scripts, kept as history. |
| `.github/workflows/collect.yml` | Self-chaining collector (see below). |
| `.github/workflows/investigate.yml` | Runs `investigate.py` on GitHub (useful when a network blocks battle.net). |
| `data/snapshots/` | Collected data (v2). |
| `data/daily/` | First version of the data (Dec 11): duplicated 4 times by ruleset and missing commodities. Keep as a record, don't analyze. |

Secrets: `.env` locally (`BNET_CLIENT_ID`, `BNET_CLIENT_SECRET`, `BNET_REGION=us`), GitHub repository secrets with the same names. Never commit `.env`.

### `data/snapshots` schema

One row per snapshot × house × source × item (basket items only).

| Column | Meaning |
|---|---|
| snapshot_utc | Collection time, UTC |
| region | `us` |
| house_id, house_name | Auction house (join `houses.csv` for ruleset and faction) |
| source | `item` (non-stackable) or `commodity` (stackable) |
| item_id | Blizzard item id (join `basket.md`) |
| n_auctions | Number of listings |
| total_quantity | Units listed |
| min_unit_price, p25_unit_price, median_unit_price | Copper per unit (10,000 copper = 1 gold). Median is per listing, not weighted by quantity. |

### Collection

- GitHub drops most scheduled runs on small repos (Dec 11–13: 3 of about 60 ran; all runs that did run were green, ~30 s each).
- Fix: each workflow run collects every hour 6 times (sleeping between), then starts the next run with `gh workflow run`. A cron every 6 h restarts the chain if it breaks. Concurrency group `collect` keeps one run at a time.
- To check: this version was sent on Dec 13. Confirm it was pushed, that a run was started by hand, and that `quick_look.py` shows close to 24 snapshots per day.

## Findings so far

- On Dec 11 the auction house was dominated by enchanting goods (Wizard Oil, Lesser Mana Oil, wands, rods). Wizard and mana oils are raid consumables for casters and healers.
- Natural flasks were already listed on Dec 11 (3–6 houses, up to ~400 units, ~30–75 gold), so their recipes were found within two days of the raids opening. Death Lotus (their herb) ~6–10 gold.
- Not listed anywhere on Dec 11: Brilliant Wizard Oil, Brilliant Mana Oil, Mageblood Elixir, Elixir of Frost Power, Major Troll's Blood Elixir, Demonic Rune and others (22 active basket items). Absence is data: not in the game yet, or not worth listing.
- With only one snapshot per day (Dec 11–13), early and not conclusive: classic flasks fell about 30% from Dec 11 to Dec 12 (Flask of the Titans 43 → 30 gold), Major Mana Potion 2.61 → 1.88; Natural Aggression flat at ~40; Fire and Frost Protection moved together.

## Next steps

**The task list lives in `PLAN.md` (in Portuguese).** Work on one task at a time, in order. When a task says "Ponto de decisão (Claude)", stop: Luis takes that decision in a separate conversation. Don't make it for him. When a task is done, remind him to tick its checkbox in PLAN.md.

Summary:

1. Confirm the self-chaining collector runs (about 24 snapshots per day).
2. Check Umbral Market history before Dec 9 for the basket items.
3. Confirm the PvE house in game; update `houses.csv`.
4. Luis writes the Dec 11 discoveries in his own words in the README "Status" section.
5. Later: load data into BigQuery and build a Looker Studio dashboard (basket price index over time, one line per category, Dec 9 marked). Show "Data by Umbral Market" if their data is used.
6. Final deliverable: one-page report in English for analytics/research people at Blizzard.
