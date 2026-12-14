# WoW: Forever — Consumables Economy

How do consumable prices in a brand-new WoW economy react as players reach level 60, raids open and the active population changes?

World of Warcraft: Forever launched on November 4, 2026, with an empty economy. That makes it a rare chance to watch a game economy form from day one.

## Hypothesis

**H1.** Demand for raid consumables (flasks, potions, food, elixirs) rises when a raid opens, and prices go up.
The first raid opened on December 9, 2026.

Prediction (written before looking at the data): prices increase in the raid's opening week.

## Status

- [ ] Step 1: check whether the Blizzard API exposes Forever auction house data (`scripts/check_api.py`)
- [ ] Step 2: start hourly data collection
- [ ] Step 3: build the consumables basket and price index
- [ ] Step 4: analysis and one-page report

## Setup

1. Create a client at https://develop.battle.net/access/clients
2. Copy `.env.example` to `.env` and fill in your client id and secret
3. `pip install -r requirements.txt`
4. `python scripts/check_api.py`

## Confirm the PvE auction house

To confirm the Alliance PvE house without relying only on the Umbral Market:

1. Log in to WoW: Forever and select an Alliance character.
2. Open the Normal/PvE Alliance auction house in game.
3. Compare several visible listings with `house 111` in the Umbral Market.
4. If they match, set `confirmed=true` for house ID `111` in `houses.csv`.
