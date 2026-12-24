# Raid week in WoW: Forever's economy

*Luis Zanetta · December 2026 · [code and data](https://github.com/luisdzanetta/wow-forever-economy)*

## Summary

WoW: Forever opened its first three raids on December 9, 2026, five weeks after launch. I tracked the prices of 152 raid consumables across all 12 auction houses to see how the economy reacted, and how much two of Blizzard's hotfixes moved it.

1. **Players stocked up early.** Consumable prices started rising about three days before the raids opened and peaked the day after, 30% to 55% above the pre-raid week.
2. **The December 11 hotfix worked.** The 25 consumables whose reagent costs were cut fell about **17% more** than unaffected ones (95% CI: 9% to 24%).
3. **The December 17 herb hotfix worked harder.** Herb-based consumables fell about **29% more** than non-herb ones (95% CI: 23% to 35%), ending around 40% below the pre-raid week.
4. **The raids also created supply.** Six items, including the four Natural Flasks, did not exist on the market until the day after the raids opened.

## Question and data

**Question:** how do consumable prices in a brand-new MMO economy react to the first raids, and to Blizzard's fixes that followed?

- **Basket:** 152 raid consumables (flasks, elixirs, potions, food, oils and stones, explosives, and the herbs behind the new flasks), curated by hand from four player guides. The API's own item classes miss real raid items, so the basket was built from how players actually use them. See [`basket.md`](basket.md).
- **Prices:** daily median price per item and auction house from Umbral Market, November 19 to December 23. Validated against my own hourly collection from Blizzard's Game Data API (11,971 matching day–house–item pairs, median difference about 0%).
- **Liquidity filter:** only item–house pairs listed on at least 6 of the 7 pre-raid days with a median of at least 10 units (1,144 of 1,496 pairs). Results barely move with stricter or looser cut-offs.
- **Method:** prices indexed to the pre-raid week (Dec 2–8 = 100). Hotfix effects measured with difference-in-differences: items a fix touched against similar items it did not, before and after, with 95% confidence intervals from an item-level bootstrap.

## Key events

Times in UTC. Blizzard's hotfix notes are dated in US time, so each one went live the evening before the UTC date shown. Also in [`data/events.csv`](data/events.csv).

| When (UTC) | Event | Source |
| --- | --- | --- |
| Nov 4, 2026 | WoW: Forever launches with an empty economy | [Warcraft Tavern](https://www.warcrafttavern.com/forever/news/world-of-warcraft-forever-is-now-live/) |
| Dec 9, 23:00 (3 pm PT) | Barrow Deeps, Hyjal Summit and Onyxia's Lair open | [Blizzard news](https://worldofwarcraft.blizzard.com/news/24320506), [time: Blizzard Watch](https://blizzardwatch.com/2026/12/03/the-first-three-world-of-warcraft-forever-raids-launch-on-december-9-heres-where-to-find-the-entrances/) |
| Dec 11 | Blizzard designer Josh Greenfield (Aggrend) says consumable costs are climbing and a fix is coming | [Warcraft Tavern](https://www.warcrafttavern.com/forever/news/undermine-real-crates-buffed-consume-crafting-costs-reduced-in-wow-forever/) |
| Dec 12, 01:07 | Hotfix notes dated Dec 11: fewer reagents for 26 consumables, 30-minute stat elixirs now last 1 hour, richer supply crates | [Blizzard forums, Kaivax](https://us.forums.blizzard.com/en/wow/p/31293259) |
| Dec 18, 01:04 | Hotfix notes dated Dec 17: herbs per node +100% (scarce, zone- and quest-specific excluded), 1–3% Black Lotus bonus on high-level herbs, mana potions drop twice as often | [Blizzard forums, Kaivax](https://us.forums.blizzard.com/en/wow/p/31374554) |

## Findings

**1. Demand moved before the raids, and the peak was short.** Elixir, potion, flask and oil prices began climbing on December 6–7, two to three days before the raids opened. The raids opened late on December 9 (23:00 UTC), so December 10 was the first full raid day, and it was the peak: oils and stones at 154, elixirs at 149, potions at 133, flasks at 119 on the all-house index. By December 12 most categories were back near 100, helped by the December 11 hotfix. Food did not react to the raids at all: it kept falling from launch, consistent with demand driven by leveling (Well Fed also grants bonus experience).

![Daily consumable price index by category](figures/index_by_category.png)

**2. The December 11 hotfix cut prices of affected items by about 17%.** Blizzard reduced reagent costs for 26 consumables (25 in the basket, listed in [`data/dec11_treated_items.csv`](data/dec11_treated_items.csv)) and doubled the duration of 30-minute stat elixirs. Between December 9–11 and December 12–17, affected items fell 17% more than unaffected flasks, elixirs and potions (95% CI: 9% to 24%). Both groups tracked each other closely before the fix, which supports reading the gap as the fix's effect.

| Treated group | Items | Item–house pairs | Effect vs. control (95% CI) |
| --- | --- | --- | --- |
| All affected items | 25 | 212 | −17% (−24% to −9%) |
| Reagent cost cut only | 18 | 153 | −21% (−28% to −13%) |
| Cost cut and duration doubled | 7 | 59 | −6% (−14% to +1%) |

Control: 51 unaffected flasks, elixirs and potions (486 pairs).

![Dec 11 hotfix: treated vs. control consumables](figures/did_dec11.png)

Affected and unaffected consumables moved together until the December 11 fix, then a gap of about 10 points opened and held. Both fell again after the December 17 herb fix.

Elixirs whose duration doubled fell less than items that only got cheaper to craft. A likely reason: each unit became worth twice the buff time, so players bought fewer units but valued each one more. With 7 items, this is a hint rather than a result.

**3. The December 17 herb hotfix cut herb-based consumables by about 29%.** Blizzard doubled the average herbs per node and made mana potions drop twice as often. Between December 13–17 and December 19–22, flasks, elixirs and potions fell 29% more than explosives, oils and stones, and food (95% CI: 23% to 35%), ending around 40% below the pre-raid week. The herbs behind the new flasks split: Death Lotus fell 60% while listings rose 29%, but Marefoil rose 22% and Demonsage barely moved. Both Marefoil and Demonsage grow only on Mount Hyjal ([Wowhead](https://www.wowhead.com/forever/item=248821/demonsage)), so they most likely fall under the notes' exclusion for zone-specific herbs, though Blizzard does not name them. On December 23 a player [asked on the official forums](https://us.forums.blizzard.com/en/wow/t/i-like-the-herbalism-changes-now-please-do-demonsage/2459172) for more Demonsage, estimating 18 per Natural Flask: a sign that the bottleneck moved there. Death Lotus had also been added to supply crates on December 11.

![Dec 17 hotfix: herb-based vs. non-herb consumables](figures/did_dec17.png)

**4. The raids created supply, not only demand.** Six items had no listings in any auction house before December 10: the four Natural Flasks and Elemental Sharpening Stone appeared the day after the raids opened, and Elixir of Frost Power on December 15. This fits recipes that drop inside the new raids.

## What it means for live ops

- **Watch the week before content opens, not only launch day.** Stockpiling began two to three days early, so a price spike on opening day is already late. A consumable price index updated hourly would show it in time.
- **Reagent cuts are a fast, measurable lever.** One hotfix moved affected prices about 17% within a day, and the effect held for the following week.
- **Supply-side fixes reach further than recipe fixes.** Doubling common herbs cut prices across every herb-based consumable, about 29%, and kept them low.
- **Check second-order effects.** After the herb fix, Marefoil rose 22% while the other flask herbs fell or held. Fixes that make one input abundant can move the bottleneck to the next one, so the inputs a fix leaves out deserve their own tracking.
- **Duration changes need their own metric.** Longer elixirs lowered cost per hour of buff more than price per unit shows. Tracking cost per raid hour would capture what players actually feel.

## Limitations

- **Listed prices, not sales.** The auction data shows what sellers ask, not what buyers pay. A listing that disappears may have sold or been cancelled.
- **A young, trending economy.** Prices were climbing for weeks before the raids as players reached level 60, and the pre-raid week already includes some stockpiling. Indexes against that week overstate how "normal" the baseline was.
- **Hotfixes overlap with other changes.** The December 11 fix also added raid herbs to supply crates, which lowers costs for some control items too, so the 17% is likely a floor. Food may use a few herbs, which would make the 29% a floor as well.
- **Short windows.** Each hotfix comparison uses four to six days after the fix. Longer-run effects need more data.
- **House-to-ruleset map not confirmed in game.** It comes from Umbral Market, which marks it unconfirmed; the results use every active house, so the map only affects labels.
- **Collection gaps.** My own hourly collection missed most of December 11–15 because of scheduling issues; Umbral's hourly history covers that gap.

## Data and sources

- Daily auction house history: [Data by Umbral Market](https://umbralmarket.com/forever).
- Hourly validation data: Blizzard Battle.net Game Data API (`dynamic-forever-us`), collected every hour since December 11.
- Raid launch: [World of Warcraft: Forever Raids Now Live!](https://worldofwarcraft.blizzard.com/news/24320506), Blizzard, December 9, 2026.
- December 11 hotfix: [WoW: Forever Hotfixes, Kaivax](https://us.forums.blizzard.com/en/wow/p/31293259), posted December 12, 01:07 UTC. Per-item reagent table: [wow.gg summary](https://wow.gg/guides/wow-forever-hotfixes-11-12-26).
- December 17 hotfix: [WoW: Forever Hotfixes, Kaivax](https://us.forums.blizzard.com/en/wow/p/31374554), posted December 18, 01:04 UTC.
- Aggrend's statement on consumable costs: [Warcraft Tavern](https://www.warcrafttavern.com/forever/news/undermine-real-crates-buffed-consume-crafting-costs-reduced-in-wow-forever/), December 11, 2026.
- Consumable basket: Wowhead, Method.gg and Conquest Capped WoW: Forever guides.
