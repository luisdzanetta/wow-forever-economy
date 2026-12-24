# WoW: Forever Consumables Economy

How did the first raids and two Blizzard hotfixes move prices in a brand-new World of Warcraft economy? An event study of 152 raid consumables across all 12 auction houses, using difference-in-differences to measure each hotfix.

![Dec 11 hotfix: treated vs. control consumables](figures/did_dec11.png)

## Findings

1. **Players stocked up early.** Consumable prices started rising about three days before the raids opened and peaked the day after, 30% to 55% above the pre-raid week.
2. **The December 11 hotfix worked.** The 25 consumables whose reagent costs were cut fell about **17% more** than unaffected ones (95% CI: 9% to 24%).
3. **The December 17 herb hotfix worked harder.** Herb-based consumables fell about **29% more** than non-herb ones (95% CI: 23% to 35%), ending around 40% below the pre-raid week.
4. **The raids also created supply.** Six items, including the four Natural Flasks, did not exist on the market until the day after the raids opened.

**[Read the full report](REPORT.md)**: methods, recommendations for live ops, and limitations.

## Data collection

- **Main series:** daily auction house history (median price) from [Data by Umbral Market](https://umbralmarket.com/forever), November 19 onward, refreshed daily by a GitHub Actions workflow.
- **Validation:** my own hourly snapshots from the Blizzard Game Data API, collected by a self-restarting GitHub Actions workflow. The Forever API was undocumented at launch: I mapped it by testing (rulesets instead of realms, stackable items under `/commodities`). Both sources agree within ~0% median difference over 11,971 day–house–item pairs.
- **Basket:** 152 consumables curated by hand from four player guides, because the API's item classes miss real raid items. See [`basket.md`](basket.md).

## Repository structure

- `REPORT.md`: findings, methods, recommendations and limitations.
- `basket.md`: curated consumable basket and categories.
- `houses.csv`: auction house to ruleset and faction map.
- `data/events.csv`: raid and hotfix dates, with sources.
- `data/dec11_treated_items.csv`: consumables affected by the December 11 hotfix.
- `data/umbral/`: daily and hourly Umbral Market history.
- `data/snapshots/`: hourly Blizzard API snapshots.
- `data/processed/`: daily prices and category indexes.
- `scripts/`: collection, transformation and analysis.
- `scripts/exploration/`: API probes and early exploration.
- `figures/`: charts.
- `.github/workflows/`: scheduled collection.

## Run the analysis

From the repository root in PowerShell, with Python 3.12:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\build_daily.py
.venv\Scripts\python scripts\price_index.py
.venv\Scripts\python scripts\did_dec11.py
.venv\Scripts\python scripts\did_dec17.py
```

The analysis runs on the committed data. Collecting new data needs Battle.net API credentials in a `.env` file (see `.env.example`).

## Status

Hourly and daily collection are still running. Next: a Looker Studio dashboard with the price index over time.

## About

Built by Luis Zanetta, senior data analyst in Brazil (product analytics, A/B testing, consumer behavior) and WoW player since 2006. [LinkedIn](https://www.linkedin.com/in/luisdzanetta/)
