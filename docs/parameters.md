# Parameters and their sources

One row per parameter in `config.yaml` that sets a number in the model. Columns:

- **Value used**: the value in `config.yaml`.
- **Exact number found**: the figure as it appears in the source, before any conversion.
- **Date**: the date (or period) the figure refers to. All pages were accessed on 2026-12-05, except the sources of Phases 4c–4d (§9, §10), accessed on 2026-12-06.
- **How read**:
  - **page**: read on the source page or document itself.
  - **page (human)**: the page refused automated access; the human read it and confirmed the figure (after Checkpoints 4 and 4b, 2026-12-05).
  - **file**: read from a data file downloaded from the source (cached in `data/raw/`).
  - **search summary**: only seen in a search-engine summary. The page refused automated access (HTTP 403) and was not read. These figures must be checked by hand.
  - **ASSUMPTION**: no source; varied in the sensitivity analysis (SPEC §4.8, `outputs/tables/sensitivity.csv`).
  - **computed**: computed by the project's code from the data.

Annual averages are used where a free source has them (tolls, cargo tonnage, container weights, and the VLCC five-year average). The dry-bulk and container freight rates are single days in 2023. The Baltic Exchange and Clarksons publish annual averages of these routes, but only to subscribers, so the rates stay ASSUMPTION ranges (human decision after Checkpoint 3).

## 1. Shipping cost per tonne per nautical mile (`costs.shipping_cost_per_tonne_nm`)

Rate per nm = freight rate on a benchmark route (USD/t) / length of that route (searoute, nm). The value used is the midpoint of the range for dry bulk, and the central value given in its row for liquid bulk and general cargo. The range ends are in `costs.shipping_cost_range_per_tonne_nm` and are used in 4.8.

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| dry_bulk (midpoint) | 0.0022 (range 0.00198–0.00272) | USD per t per nm | mean of the C5 midpoint 0.00239 and C3 0.00198 | computed from the 3 rows below | 2023 | computed; **ASSUMPTION** range |
| C5 Capesize, Port Hedland → Qingdao (3,531 nm) | 0.00205–0.00272 | USD per t per nm | "7.25 USD/t" (late Aug 2023) and "9.60 USD/t" (19 Sep 2023) | [Argus, "Pacific Capesize rates hit 2023 high"](https://www.argusmedia.com/en/news-and-insights/latest-market-news/2490732-pacific-capesize-rates-hit-2023-high) | Aug–Sep 2023 (single days) | search summary |
| C3 Capesize, Tubarão → Qingdao (11,137 nm) | 0.00198 | USD per t per nm | "22 USD/t" | same Argus article | 19 Sep 2023 (single day) | search summary |
| (dropped) C3 bid | not used | USD/t | "19.5" | [S&P Global Platts Dry Freight Wire PDF](https://www.spglobal.com/platts/plattscontent/_assets/_files/en/productsservices/market-reports/dry-freight-wire-030818.pdf) | not confirmed (the file name suggests 2018) | search summary; dropped because its date could not be confirmed |
| liquid_bulk (central) | 0.00201 (range 0.00188–0.00358) | USD per t per nm | central = five-year average 11.74 USD/t; upper bound 20.91 USD/t; lower bound about 11.0 USD/t; TD3C Ras Tanura → Ningbo = 5,844 nm | computed from the row below (human decision after Checkpoint 4: the five-year average is the central value, 20.91 the upper bound) | — | computed; **ASSUMPTION** range |
| VLCC TD3C, Middle East Gulf → China | 11.74 (central), 20.91 (upper), 11.0 (lower) | USD/t | "20.91 USD/t" on 21 Jun 2023, near a peak; five-year average "11.74" USD/t; rates "surged 90% since the start of June" (so about 11.0 USD/t at the start of June = 20.91 / 1.9) | [S&P Global Commodity Insights, "Global VLCC freight points downward as Saudi crude production cuts bite"](https://www.spglobal.com/commodity-insights/en/news-research/latest-news/crude-oil/062223-global-vlcc-freight-points-downward-as-saudi-crude-production-cuts-bite-sources) | 21 Jun 2023 (single day) and a five-year average | page (human) |
| VLCC Ras Tanura → Ningbo, 270 kt (check) | inside the range | USD/t | "WS 54.00" = "14.22" USD/t | [Argus Tanker Freight sample report](https://view.argusmedia.com/rs/584-BUW-606/images/PRO-sample-report-Argus_Tanker_Freight-102523.pdf?version=0) | 25 Oct 2023 (single day) | page |
| general (central) | 0.00606 (range 0.00467–0.00608) | USD per t per nm | central: composite mean 1,385.75 USD per FEU / 19.66 t = 70.49 USD/t, minus the Suez toll 6.79 = 63.70 USD/t, / 10,514 nm. Lower: Shanghai → Rotterdam mean 1,099 → 49.11 USD/t → 0.00467. Upper: composite on its higher date, 1,389.5 → 63.89 USD/t → 0.00608 | computed from the 6 rows below (human decision after Checkpoint 4b: composite = central, Shanghai → Rotterdam = lower bound) | 2023 | computed; composite treated as a voyage of the Shanghai → Rotterdam length: **ASSUMPTION**; upper bound: **ASSUMPTION** |
| Drewry WCI, composite | 1,389.5 USD per 40 ft | USD per FEU | "1,389.5" (composite index) | [AJOT, Drewry World Container Index, 5 Oct](https://www.ajot.com/news/drewry-world-container-index-05-oct) | 5 Oct 2023 (single day) | page (human) |
| Drewry WCI, composite | 1,382 USD per 40 ft | USD per FEU | "1,382" (composite index) | [AJOT, Drewry World Container Index, November 30th](https://www.ajot.com/news/drewry-world-container-index-november-30th) | 30 Nov 2023 (single day; before the Red Sea attacks) | page (human) |
| Drewry WCI, single route Shanghai → Rotterdam, low end | 1,027 USD per 40 ft | USD per FEU | "1,027" for the Shanghai → Rotterdam route (the composite index on the same page: 1,389.5) | [AJOT, Drewry World Container Index, 5 Oct](https://www.ajot.com/news/drewry-world-container-index-05-oct) | 5 Oct 2023 (single day) | page (human) |
| Drewry WCI, single route Shanghai → Rotterdam, high end | 1,171 USD per 40 ft | USD per FEU | "1,171" for the Shanghai → Rotterdam route (the composite index on the same page: 1,382) | [AJOT, Drewry World Container Index, November 30th](https://www.ajot.com/news/drewry-world-container-index-november-30th) | 30 Nov 2023 (single day; before the Red Sea attacks) | page (human) |
| Tonnes per loaded TEU | 9.83 (19.66 per 40 ft) | t per TEU | 772.4 Mt of goods in large containers (EU27) | [Eurostat API, table mar_mg_am_cwhc](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/mar_mg_am_cwhc?format=JSON&lang=EN&time=2023) | calendar 2023 (annual) | page (API) |
| Loaded TEU (denominator of the row above) | 78.59 M | TEU | 96.68 M TEU in total, 18.09 M of them empty | [Eurostat API, table mar_mg_am_cvh](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/mar_mg_am_cvh?format=JSON&lang=EN&time=2023) | calendar 2023 (annual) | page (API) |

Until Checkpoint 4b the model used the single route Shanghai → Rotterdam. After Checkpoint 4b (human decision) the **composite** is the central global container rate and the single route is the lower bound. The composite averages 8 east-west routes, including the transpacific, so it has no length of its own. It is converted with the Shanghai → Rotterdam length and the Suez toll, like the route figures (`ASSUMPTION`). The human confirmed all four Drewry figures on the AJOT pages.

## 2. Canal tolls (`costs.toll_per_tonne`) and the revenue sanity check

Toll per tonne = official toll revenue / official **cargo** tonnage of the same period. Both canal authorities also publish ship-size tonnages, which are not cargo and are **not** used: Suez net tonnage (SCNT) 1,409,882 thousand t in 2022, and Panama PC/UMS 511,136,710 in FY2023. (Checkpoint 3 divided by these by mistake, giving 5.67 and 6.45 USD/t. This was corrected in Phase 4.)

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| toll_per_tonne.suez | 6.79 | USD/t | 8.0 bn USD / 1,177.43 Mt | computed from the 2 rows below | calendar 2022 | computed |
| official_toll_revenue_usd.suez | 8.0e+9 | USD/yr | "8 bn USD", 23,851 ships | [Hellenic Shipping News / AFP, "Egypt's Suez Canal nets $8bn in new annual record"](https://www.hellenicshippingnews.com/egypts-suez-canal-nets-8bn-in-new-annual-record/) (27 Jan 2023); also [The Star, 26 Jan 2023](https://www.thestar.com.my/news/world/2023/01/26/egypt039s-suez-canal-hits-record-high-revenue-of-8-bln-usd-in-2022) | calendar 2022 (annual) | page |
| official_cargo_tonnes.suez | 1.17743e+9 | t/yr | "1,177,430" thousand t, Table 4 "Cargo ton by Direction" | [Suez Canal Authority, Navigation Report 2022](https://www.suezcanal.gov.eg/English/Downloads/DownloadsDocLibrary/Navigation%20Reports/Annual%20Reports%E2%80%8B%E2%80%8B%E2%80%8B/2022.pdf) | calendar 2022 (annual) | page |
| toll_per_tonne.panama | 11.53 | USD/t | 3,348 M USD / 290.37 Mt | computed from the 2 rows below | FY2023 | computed |
| official_toll_revenue_usd.panama | 3.348e+9 | USD/yr | "3,348" million USD tolls, Table 1 "Total Panama Canal Traffic" | [Panama Canal Authority, FY2023 traffic tables](https://pancanal.com/wp-content/uploads/2023/11/01-Panama-Canal-Traffic.pdf) | FY2023, Oct 2022 – Sep 2023 (annual) | page |
| official_cargo_tonnes.panama | 2.9037e+8 | t/yr | "285,779,790" long tons of cargo (× 1.016047 t per long ton) | same table | FY2023 (annual) | page |

The toll revenue comparison is a **sanity check only**. It is not used in the LP and is not a calibration target. The ratio modeled / official revenue equals modeled canal tonnes / official cargo tonnes. Official canal tonnages also differ from the PortWatch tonnages the model is scaled to:

- Suez: authority 1,177 Mt vs PortWatch 1,001 Mt (pre-crisis mean); ratio 0.85.
- Panama: authority 290 Mt vs PortWatch 322 Mt; ratio 1.11.

## 3. Panama ship-size rows (`costs.panama_eligible_share`)

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| panama_eligible_share.liquid_bulk | 0.6 | share of tonnes | none | — | — | **ASSUMPTION** |
| panama_eligible_share.dry_bulk | 0.5 | share of tonnes | none (partial evidence below) | — | — | **ASSUMPTION** |
| panama_eligible_share.general | 0.8 | share of tonnes | none | — | — | **ASSUMPTION** |
| Evidence: Neopanamax lock limits | not used directly | m | "370.33" m length overall, "15.24" m draft | [Panama Canal Authority](https://pancanal.com/en/?p=11957) | 14 Jun 2021 | page |
| Evidence: Neopanamax size | not used directly | DWT | "120,000" DWT | [Wikipedia, "Panamax" (Neopanamax section)](https://en.wikipedia.org/wiki/Panamax) | current page | page |
| Evidence: iron ore on ships too big for Panama | not used directly | % of Australian iron ore exports | "77.3%" on Capesize and Newcastlemax, "16.0%" on VLOCs (93.3% in all) | [Banchero Costa via Hellenic Shipping News](https://www.hellenicshippingnews.com/dry-bulk-shipping-australian-iron-ore-exports-command-more-than-50-of-the-global-market-share/) | Jan–Sep 2025, published 1 Nov 2025 | page |

No public source gives these shares by class. The [UNCTAD Review of Maritime Transport 2024, chapter II](https://unctad.org/system/files/official-document/rmt2024ch2_en.pdf) gives fleet shares by ship type, not by size.

## 3b. Bypass pipelines (`pipelines`, SPEC §3.8; crude oil only since Checkpoint 4b)

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| capacity_million_bpd.saudi_uae (East-West GULF → REDSEA + Abu Dhabi GULF → OMAN, one shared row) | 4.7 (= 234.0 Mt/yr) | million b/d | "Saudi Aramco's East-West crude oil pipeline and the UAE's Abu Dhabi pipeline together could provide about 4.7 million b/d of capacity to bypass the strait" | [US EIA, World Oil Transit Chokepoints](https://www.eia.gov/international/analysis/special-topics/World_Oil_Transit_Chokepoints) | last updated 3 Mar 2026 | page |
| capacity_million_bpd.goreh_jask (GULF → OMAN) | 0.3 (= 14.9 Mt/yr) | million b/d | "The pipeline's effective capacity remains around 0.3 million b/d" | same EIA page | 3 Mar 2026 | page |
| capacity_million_bpd.sumed (REDSEA → MED_E, northbound) | 2.5 (= 124.5 Mt/yr) | million b/d | SUMED "transports crude oil north through Egypt between the ports of Ain Sukhna and Sidi Kerir" and "has a capacity of 2.5 million b/d" | same EIA page | 3 Mar 2026 | page |
| barrels_per_tonne | 7.33 | barrels per metric tonne of crude | Standard factors table: "Metric tonne 7.33" barrels (slide 4); "Brent – 7.52", "Dubai – 7.20" barrels per metric tonne (slide 5) | [OPEC Secretariat, "Conversion Factors (volume to mass and vice versa)", Joint APEC-JODI Workshop on Oil and Gas Statistics](https://www.jodidata.org/_resources/files/events/joint-apec-jodi-training-workshop-on-oil-and-gas-statistics/04.-conversion-factors-volume-to-mass-and-vice-versa.pdf) | Tokyo, June 2019 | page |
| tariff_usd_per_t | 5.0 per pipeline used | USD/t | — (about 0.68 USD per barrel; covers the tariff and the extra port handling) | — | — | **ASSUMPTION** (sensitivity ×0.5 / ×1.5) |
| max_chain | 2 | pipelines in a row | — | — | — | **ASSUMPTION** |
| crude_only, crude_oil | true; HS ["2709"] | HS prefix | — | human decision after Checkpoint 4b ("restrict all four pipelines to crude oil (HS 2709)") | — | human decision |

EIA gives **capacity, not spare capacity**. The page does not say how much of the 4.7 million b/d is already used. The model's baseline already ships 90.2 Mt (BACI, before s) of Saudi **crude** exports from REDSEA and 32.7 Mt of UAE crude exports from OMAN, because the port-based split weights put them there. In reality, part of these tonnes reaches the coast through the same pipelines, so the model's room to bypass Hormuz is an upper bound. Human decision after Checkpoint 4b: keep the total EIA capacity and keep the pipelines open at baseline; report baseline use and spare capacity (`outputs/tables/baseline_pipelines.csv`). The sensitivity analysis halves the pipeline capacity, and also removes the pipelines.

## 4. Other cost parameters

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| costs.holding_rate_per_day | 0.00025 | share of cargo value per day | about 9% per year | SPEC.md §3.2 default | — | **ASSUMPTION** |
| costs.lost_trade_factor | 0.5 | share of cargo value per unserved tonne | penalty P[k] = c_min[k] + factor × value per tonne (revealed-preference floor; c_min = cheapest baseline route cost of k, tolls included) | SPEC.md §3.2 default; floor by human decision at the Checkpoint 4c review | — | **ASSUMPTION** (floor: human decision) |
| routing.speed_knots | 14 | knots | — | SPEC.md §3.2 default | — | **ASSUMPTION** |

## 5. Capacities, scale factor and Panama friction

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| capacity.percentile | 99 | percentile of daily tonnes | — | SPEC.md §3.4 default | — | **ASSUMPTION** |
| capacity window | 2019-01-01 to 2023-10-31 | dates | — | SPEC.md §3.4 | — | SPEC |
| capacity.field | PortWatch `capacity` | t per day | daily estimated cargo tonnes | [IMF PortWatch, Daily Chokepoints Data](https://portwatch.imf.org/) | 2019-01-01 to 2026-11-29 | page (API, cached in data/raw/) |
| scale factor s | 1.2615 | — | observed 3,858 Mt / modeled 3,058 Mt (Malacca + Suez + Panama; pipelines and, since Phase 4c, the Central Asian gateway rows kept at their capacity, so s is found by repeating s ← s × observed / modeled) | computed (SPEC §3.4) | pre-crisis window | computed, **in-sample** |
| Panama friction f | 2.88 | USD/t on every route through Panama | modeled baseline Panama flow 323.0 Mt vs target 321.7 Mt | computed by bisection (SPEC §3.7) | pre-crisis window | computed, **in-sample** |
| calibration.panama_friction search interval, tolerance, steps | [0, 100], 0.5 Mt, 40 | USD/t, Mt, steps | — | — | — | **ASSUMPTION** |
| fit_second_reference | Bosporus, 2024-01-01 to 2024-12-31 | dates | observed 2024: 433.4 Mt (2019–23 mean 436.5 Mt); modeled 456.8 Mt (ratio 1.05 and 1.05) | human decision before Phase 4c (demand is BACI 2024; the 2019–23 mean includes years when Ukraine's sea exports were disrupted) | 2024 | human decision; reporting only (not used to calibrate) |

s and f are the only numbers fitted to data, and both are fitted to the pre-crisis baseline only. The 2024 Red Sea and 2026 Hormuz / Bab-el-Mandeb validations use no fitted number, so they are out-of-sample tests. The LP flow moves in steps, so f stops at the closest step: 323.0 Mt, 1.3 Mt above the target.

## 6. Demand

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| quantity_cleaning.low_ratio | 0.2 | × reference unit value | — | human decision after Checkpoint 3 (band 0.2×–5×; only the lower side applied, see `config.yaml`) | — | human decision |
| quantity_cleaning.min_tonnes | 1,000,000 | t per flow | — | — | — | **ASSUMPTION** |
| not_seaborne | ["2716", "71"] (electricity; precious stones, metals, jewellery) | HS code | HS 71: 0.58 Mt but 0.735 tn USD of kept demand (4.9% of value) | human decision after Checkpoint 3 (2716) and Checkpoint 4 (71: travels by air) | — | **ASSUMPTION** (2716, accepted) / human decision (71) |
| energy_reporting | ["27"] | HS prefix | — | human decision after Checkpoint 3 | — | human decision |
| land_pairs.continental_europe | MDA, BLR, ALB, BIH, MNE, MKD, SRB, CHE (+ the EU members of land_pairs.eu) | ISO3 | trade removed by this rule only: 0.23% of world BACI tonnes, 0.86% of value (BACI 2024, before s). Ukraine removed after the Checkpoint 4b follow-ups (58 pairs, 50.6 Mt back in the model, e.g. UKR → ESP 12.8 Mt). Norway removed before Phase 4c: NOR → POL (13.36 Mt) is 78% crude oil (HS 2709, 10.43 Mt), HS 2517 1.57 Mt and only 1.5% gas (HS 2711, 0.20 Mt) — carried by tanker, not Baltic Pipe gas | human decision after Checkpoint 4b; Ukraine removed after the Checkpoint 4b follow-ups and Norway removed before Phase 4c, both by human decision (the Western Balkans list is ours; BACI has no Kosovo code) | — | **ASSUMPTION** (human decision) |
| land_pairs.central_asia | KAZ, UZB, KGZ, TJK, TKM with CHN, RUS | ISO3 | 16 country pairs with trade, 0.72% of world tonnes (0.24% removed by this rule alone); largest TKM → CHN 19.0 Mt, 99% HS 27 (pipeline gas) | gateways doc §2.1 ("Trade with China, Russia and neighbours stays excluded"); the rule for UZB/TKM–CHN and UZB/TJK/TKM–RUS is ours | — | **ASSUMPTION** (listed at Checkpoint 4c) |
| Inland-to-inland pairs (Phase 4c) | dropped | — | 3.12 Mt, 1.28 bn USD (e.g. KAZ ↔ UZB) | ours: such trade never reaches the sea | — | **ASSUMPTION** (listed at Checkpoint 4c) |
| commodity_classes, dry-bulk refinements | 13 HS codes (see `config.yaml`) | — | — | — | — | **ASSUMPTION** |
| Country split weights (USA, CAN, RUS, CHN, IND, MEX, SAU, ARE, FRA) | `data/processed/country_to_region.csv` | share of the country's port tonnes | 2024 port export / import tonnes | [IMF PortWatch, Daily Ports Data](https://portwatch.imf.org/) | 2024 (annual) | page (API) |

## 7. Scenarios and sensitivity

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| incidence.exporter_share | 0.5 | share of a pair's cost change | — | SPEC.md §4.6 default | — | **ASSUMPTION** |
| scenarios.cap_methods | relative (primary), absolute (robustness) | — | — | human decision after Checkpoint 4 | — | human decision |
| scenarios.reference_windows | 2019-01-01 to 2023-10-31; 2023-01-01 to 2023-10-31 | dates | — | SPEC §3.4; human decision after Checkpoint 4 | — | SPEC / human decision |
| scenarios.cap_reference | pre_crisis (2019-01 to 2023-10) | — | — | same window as the calibration | — | **ASSUMPTION** |
| classification.threshold | 0.5 | substitutability index | index = net lost trade / Δ social cost; non-substitutable if > 0.5 | human decision after Checkpoint 4b ("lost trade > 50% of the closure cost") | — | human decision |
| net lost trade (in the index) | value of lost trade − saved shipping | — | keeps the index between 0 and 1; formula in [model.md](model.md) | ours; approved by the human after the Checkpoint 4b follow-ups | — | **ASSUMPTION** (approved) |
| classification.borderline_band | 0.05 | index (5 percentage points) | flag `borderline` when 0.45 ≤ index ≤ 0.55 | human decision after the Checkpoint 4b follow-ups | — | human decision |
| log rule (robustness note only) | log-distance of the average shadow price to the rerouting premium vs the penalty | — | — | Checkpoint 4b rule, kept as `classification_log_rule` | — | **ASSUMPTION** |
| scenarios.auto_cap.threshold_pct | 20 | % change vs cap reference | — | human decision after Checkpoint 4b | — | human decision |
| scenarios.auto_cap.never_capped | Suez, Cape of Good Hope, Southeast Asian straits (Malacca, Sunda) | — | — | human decision after Checkpoint 4b ("the ones being compared") | — | human decision |
| incidence.provisional | (empty) | ISO3 | — | human decision after Checkpoint 4b (KAZ, KGZ, TJK, TKM, UZB, ARM until Phase 4c is done); emptied at the Checkpoint 4c review ("Set provisional = False"), column kept | — | human decision |
| index clipping | clip to [0, 1]; flag `index_clipped` when the raw index is outside [−0.01, 1.01]; empty when Δ social cost < 1 million USD (also when negative) | — | e.g. 49.5-percentile run, Malacca closure: rerouting 6.22 bn, net lost trade −0.21 bn, raw index −0.035 | ours (Phase 4c), replaces the earlier error rule; see [model.md](model.md) §1 | — | **ASSUMPTION** (approved at the Checkpoint 4c review) |
| sensitivity.lost_trade_factors | 0.25, 0.75, 1.0 | — | — | SPEC §4.8 (±50%) + human decision after Checkpoint 4 (1.0) | — | SPEC / human decision |
| sensitivity.factor | 0.5 | ± share | also applied to each class's freight rate (×0.5 / ×1.5 of the central value), in addition to the sourced [low, high] range | SPEC.md §4.8; per-class freight runs by human decision after the Checkpoint 4b follow-ups | — | SPEC / human decision |
| sensitivity.percentile_cap | 100 | percentile | 99 × 1.5 = 148.5 is not a percentile | — | — | **ASSUMPTION** |
| validation_2026.compare | Hormuz, Bab-el-Mandeb, Suez, Cape, Southeast Asian straits | — | — | — | — | **ASSUMPTION** |

## 8. Exchange rates (`currency`)

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| currency.kzt_per_usd_2025 | 521.59 | KZT per USD | row "1 US DOLLAR", column "2025": "521.59"; note in the file: "The average exchange rate for the period is calculated as the arithmetic average for the working days of the period." | [National Bank of Kazakhstan, "Official exchange rates, 2025"](https://nationalbank.kz/file/download/115791), linked from ["Official Foreign Exchange Rates on average for the period"](https://nationalbank.kz/en/news/oficialnye-kursy) (file published 05.01.2026) | calendar 2025 (average of working days) | file (cached at `data/raw/nbk/official_rates_average_2025.xlsx`) |
| (check) NBK macroeconomic survey | not used | KZT per USD | "521.6" in the 2025 column of the table "USD/KZT exchange rate, average for the year" | [National Bank of Kazakhstan, Macroeconomic survey (November 2026 results)](https://nationalbank.kz/en/news/macrosurvey/rubrics/2210) | 2025 | page |

## 9. Central Asian gateways (`central_asia`, SPEC Phase 4c)

Most figures come from the human's specification [central_asia_gateways.md](central_asia_gateways.md) ("the gateways doc", compiled 2026-12-05). The coding agent did not reopen those sources. The "How read" column keeps the doc's own status:
- **doc: page** — read by the doc's author from the source itself.
- **doc: excerpt** — a search excerpt of the page.
- **doc: secondary** — a third-party outlet.

Coordinates and distances were added by the coding agent.

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| inland_nodes | INL_KAZ, INL_UZB, INL_KGZ, INL_TJK, INL_TKM, INL_ARM | — | — | gateways doc §2.1; SPEC §4.6 (Armenia) | — | human decision |
| origins.KAZ_west (liquid bulk) | Atyrau 47.11667, 51.88333 | lat, lon | 47°07′00″N 51°53′00″E | [Wikipedia, Atyrau](https://en.wikipedia.org/wiki/Atyrau) | — | page (2026-12-06) |
| origins.KAZ_centre (dry bulk, general) | Karaganda 49.80278, 73.10556 | lat, lon | 49°48′10″N 73°06′20″E | [Wikipedia, Karaganda](https://en.wikipedia.org/wiki/Karaganda) | — | page (2026-12-06) |
| origins of UZB, KGZ, TJK, TKM, ARM | capitals: Tashkent, Bishkek, Dushanbe, Ashgabat, Yerevan | lat, lon | `capitalCity`, `latitude`, `longitude` | World Bank country API (`data/raw/gdp/countries_page1.json`) | — | file |
| places.Erzurum, places.Xian | 39.90861, 41.27694; 34.26111, 108.94222 | lat, lon | 39°54′31″N 41°16′37″E; 34°15′40″N 108°56′32″E | [Wikipedia, Erzurum](https://en.wikipedia.org/wiki/Erzurum); [Wikipedia, Xi'an](https://en.wikipedia.org/wiki/Xi%27an) | — | page (2026-12-06) |
| ports (Novorossiysk, Ust-Luga, Poti, Mersin, Ceyhan, Lianyungang, Bandar Abbas, Aktau, Baku) | PortWatch port ids and coordinates | — | Ceyhan = PortWatch "Botas" (port162), the BOTAŞ terminal | IMF PortWatch ports database (`data/processed/ports.csv`) | — | file; Botas = Ceyhan **ASSUMPTION** |
| fixed_km: Karaganda → Poti | 3,550 | km | Zhana-Karagandy → Batumi/Poti 3,550 km | [TITR wagon cargo tariffs 2026](https://middlecorridor.com/images/tariffs/2026/6-en-fix.pdf) | 2026 | doc: page |
| fixed_km: Atyrau → Poti | 2,025 | km | Kulsary → Batumi/Poti 2,025 km | same | 2026 | doc: page; Kulsary for Atyrau **ASSUMPTION** |
| fixed_km: Karaganda → Mersin | 3,742 + great circle Erzurum → Mersin × circuity (= 4,582 km) | km | Zhana-Karagandy → Kars → Erzurum 3,742 km | same | 2026 | doc: page; extension **ASSUMPTION** |
| fixed_km: Atyrau → Novorossiysk (CPC) | 1,511 | km | CPC length 1,511 km | Interfax, 1 Oct 2025 (gateways doc §3.1) | 2025 | doc: excerpt |
| fixed_km days (holding cost on land) | Karaganda → Poti 17; Atyrau → Poti 9; Karaganda → Erzurum 9 (+ Erzurum → Mersin at rail_km_per_day = 12.2 days in all) | days | Zhana-Karagandy → Batumi/Poti 17; Kulsary → Batumi/Poti 9; Zhana-Karagandy → Kars → Erzurum 9 | TITR tariffs 2026 (gateways doc §3.2) | 2026 | doc: page; holding on land by human decision at the Checkpoint 4c review |
| rail_km_per_day | 261.2 | km per day | 21,937 km / 84 days (the 7 rows of the TITR table) | computed from TITR tariffs 2026 (gateways doc §3.2) | 2026 | computed; using it for every rail leg without a TITR time **ASSUMPTION** (human decision: "distance / an average rail speed") |
| holding on pipelines (CPC, Atyrau–Samara, BTC) | 0 days | — | — | as for the bypass pipelines (§3b) | — | **ASSUMPTION** |
| circuity | 1.25 (sensitivity 1.1, 1.4) | × great circle | — | gateways doc §2.4 | — | **ASSUMPTION** |
| earth_radius_km | 6,371.0088 | km | IUGG mean Earth radius | standard constant | — | constant |
| rail_usd_per_tkm.dry_bulk | 0.0165 | USD per t-km | coal 58.59 USD/t / 3,550 km | TITR tariffs 2026 (gateways doc §3.2) | 2026 | doc: page (derived) |
| rail_usd_per_tkm.general | 0.028 | USD per t-km | mean of ferrosilicon 94.51 / 3,550 and non-ferrous metals 140.28 / 4,669 | same | 2026 | doc: page (derived) |
| rail_usd_per_tkm.liquid_bulk | 0.069 | USD per t-km | LPG 140.06 USD/t / 2,025 km | same | 2026 | doc: page (derived); used for Russian, Chinese and Iranian rail too (**ASSUMPTION**, gateways doc §4) |
| ktz_check (check only) | 8.53 KZT = 0.0164 USD per t-km | — | KTZ 2025 freight revenue KZT 2,463,197 million / 288.8 bn t-km | [KTZ HKEX filing](https://www1.hkexnews.hk/app/sehk/2026/108706/a134799/sehk26063003561.pdf) | 2025 | doc: page; agrees with the TITR coal rate (0.0165) |
| handling_usd_per_t | 19.80 at every rail gateway port (sensitivity: Ust-Luga only) | USD/t | Ust-Luga coal handling 19.80 USD/t | Times of Central Asia, 12 Nov 2026 (gateways doc §3.4) | Nov 2026 | doc: excerpt; use at every port **ASSUMPTION** |
| pipeline_tariff_kzt_per_t_per_1000km | 4,963.25 (= 9.516 USD/t per 1,000 km; CPC 1,511 km → 14.38 USD/t) | KZT/t per 1,000 km | 4,963.25 | [KazTransOil tariffs](https://kaztransoil.kz/en/to_customers/tariffs/tariffs_for_oil_transportation_sevices) | 2026 | doc: excerpt; also for CPC, Transneft and BTC (**ASSUMPTION**; CPC tariff not found) |
| pipeline_tariff_upper_kzt (sensitivity) | 11,300 | KZT/t per 1,000 km | Kenkiyak–Atyrau export tariff | Interfax, 20 May 2025 | 2025 | doc: excerpt |
| caspian.usable_load | 0.775 (Caspian km × 1/0.775; Aktau → Baku great circle 389 km) | share of capacity | 75–80% | Caspian Policy Center via Times of Central Asia | 2026 | doc: excerpt; the split and the Aktau → Baku leg **ASSUMPTION** |
| capacity gw_cpc | 72.5 | Mt/yr | CPC capacity, Kazakh section | Interfax, 16 Oct 2025 | 2025 | doc: excerpt |
| capacity gw_btc | 2.2 (policy 7) | Mt/yr | agreed Kazakh BTC transit; target 7 | Daryo, 28 Jan 2025; S&P Global | 2025 | doc: excerpt |
| capacity gw_titr (Middle Corridor, Poti + Türkiye) | 4.5 (policy 10) | Mt/yr | 4.48 Mt in 2024 (peak), 4.12 Mt in 2025; 2027 target 10 | Astana Times, Mar 2026; Caliber | 2024–2027 | doc: excerpt; 2024 peak as capacity **ASSUMPTION** |
| atyrau_samara_bpd | 350,000 → 17.43 Mt/yr (sensitivity ±30%) | b/d | ~350,000 b/d nominal | OilPrice | — | doc: secondary |
| observed_capacity gw_ru_rail | 21.5 × 1.2 = 25.8 | Mt/yr | Kazakh exports in transit through Russia 21.5 Mt (2025) | KTZ, 2026 | 2025 | doc: excerpt; headroom **ASSUMPTION** |
| observed_capacity gw_cn_lyg | 5.16 × 1.5 = 7.74 | Mt/yr | Lianyungang base 5.16 Mt | DKNews | 2025 | doc: excerpt; headroom **ASSUMPTION** |
| observed_capacity gw_ir | (3.5 + 1.5) × 1.5 = 7.5 | Mt/yr | Kazakhstan–Iran 3.5 Mt; Uzbek cargo via Turkmenistan into Iran 1.5 Mt | Qazinform; Eurasianet | 2025 | doc: excerpt; headroom and adding the 1.5 Mt first **ASSUMPTION** |
| sensitivity.headroom | 1.0, 1.5, 2.0 (also sets gw_titr = 4.12 × headroom) | × observed flow | — | gateways doc §4 | — | doc; gw_titr in these runs **ASSUMPTION** |
| restriction.cut (S3, S5) | 0.97 on dry bulk of the Russian rail links | share | Kazakh coal transit to Europe via Russia 1 Mt → 0.03 Mt, Aug → Oct 2026 | Times of Central Asia | 2026 | doc: excerpt; a dry-bulk row at 3% of gw_ru_rail **ASSUMPTION** |
| scenarios (S1–S5-full, S6 = policy) | S5: Hormuz, Bab-el-Mandeb and Bosporus capped at their observed 2026 levels (validation B stage 2: relative caps, ±20% rule); S5-full (Hormuz and Bab-el-Mandeb fully closed, Bosporus open), called S5-worst until the Checkpoint 4d review; both with the Russian rail restriction | — | — | gateways doc §2.5; human decisions at the Checkpoint 4c and 4d reviews | — | human decision |
| scale factor for INL_ pairs (sensitivity) | s = 1 (other pairs keep s = 1.2615) | — | — | human decision at the Checkpoint 4c review | — | human decision |
| observed_2025_mt (validation only) | CPC 64.8; Atyrau–Samara 9.2; BTC 1.263; TITR 4.12; Russian rail 21.5 (coal via Russian ports 11.7); Lianyungang 5.16; Iran 3.5 (KAZ) + 1.5 (UZB) | Mt | — | gateways doc §3.1, §3.4 (Kazakh Energy Ministry via Times of Central Asia; KazTransOil; Astana Times; KTZ; DKNews; Qazinform; Eurasianet) | 2025 | doc: excerpt |
| container_usd_per_feu (sensitivity) | 6,450–6,900 (June 2026); 5,600–5,700 (Aug 2025) | USD per FEU | Xi'an → Alyat/Baku | TCRC via Georgia Today; Argus via index1520 | 2025–2026 | doc: excerpt (secondary) |
| tonnes_per_feu | 19.66 | t per FEU | 2 × 9.83 t per loaded TEU | Eurostat (§1 above) | 2023 | file |
| container rail rate (sensitivity, general cargo) | mid-price / 19.66 / (great circle Xi'an → Baku × circuity) | USD per t-km | — | computed | — | computed; method **ASSUMPTION** |

## 10. Supplier switching for crude oil (`switching`, SPEC Phase 4d)

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| switching.delta_usd_per_t | 9.47 | USD per tonne | 2024 monthly "Crude oil, Brent" and "Crude oil, Dubai" ($/bbl); mean of the 12 monthly \|Brent − Dubai\| = 1.292 USD/bbl; × 7.33 bbl/t (`pipelines.barrels_per_tonne`) | [World Bank Commodity Price Data (The Pink Sheet), monthly prices](https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx), sheet "Monthly Prices" ("Updated on December 02, 2026"), linked from [worldbank.org/en/research/commodity-markets](https://www.worldbank.org/en/research/commodity-markets) | Jan–Dec 2024 | file (cached at `data/raw/worldbank/CMO-Historical-Data-Monthly.xlsx`; months in `data/processed/crude_spread_2024.csv`) |
| (comparison) \|annual mean Brent − annual mean Dubai\| | not used | USD per tonne | 1.042 USD/bbl → 7.64 USD/t | same file | 2024 | file |
| switching.delta_multipliers | 0, 2 | × delta | — | human decision at the Checkpoint 4c review | — | human decision |
| switching.supply_headroom | 0 (base); 0.05 (sensitivity) | share of baseline exports | — | human decision at the Checkpoint 4c review ("+5% as an ASSUMPTION") | — | **ASSUMPTION** |
| importer penalty P_j | tonne-weighted mean of the Model F penalties of j's baseline crude pairs | USD per tonne | — | ours (SPEC §4d.6) | — | **ASSUMPTION** (listed at Checkpoint 4d) |
| value per tonne of a new pair | the exporter's tonne-weighted average crude value per tonne | USD per tonne | — | ours (SPEC §4d.6) | — | **ASSUMPTION** (listed at Checkpoint 4d) |
| switching.sanctions.exporter | RUS (its crude gets the supply units BALTIC:RUS, BLACK:RUS, KR:RUS) | — | — | human decision at the Checkpoint 4d review (step c) | — | human decision |
| switching.sanctions.importers (EU27) | the 27 EU member states: no new or expanded flow from a Russian unit (the b-copy ≤ BACI 2024 stays) | — | Art. 3m(1): ban on imports of crude oil (CN 2709 00) originating in or exported from Russia; Art. 3m(3)(a): from **5 December 2022**; Art. 3m(3)(d), recital 16: pipeline crude exempt | [Council Regulation (EU) 2022/879 of 3 June 2022](https://eur-lex.europa.eu/eli/reg/2022/879/oj), OJ L 153, 3.6.2022, p. 53 | in force 2022–2026 | page |
| switching.sanctions.importers (GBR) | United Kingdom | — | the import ban on Russian oil was inserted into SI 2019/855 by SI 2022/850; SI 2022/1122, regulation 3, brought its start date forward to 5 December 2022 (reg. 46Z3 of SI 2019/855) | The Russia (Sanctions) (EU Exit) (Amendment) (No. 14) Regulations 2022, [SI 2022/850](https://www.legislation.gov.uk/uksi/2022/850); The Russia (Sanctions) (EU Exit) (Amendment) (No. 16) Regulations 2022, [SI 2022/1122, made 1 November 2022](https://www.legislation.gov.uk/uksi/2022/1122/made) | in force 5 Dec 2022 | SI 2022/1122: page; both **verified by the human** (Checkpoint 5 answers) |
| switching.sanctions.importers (USA) | United States | — | Sec. 1(a)(i): "the importation into the United States of the following products of Russian Federation origin: crude oil; ..." | [Executive Order 14066 of 8 March 2022](https://www.govinfo.gov/content/pkg/DCPD-202200148/html/DCPD-202200148.htm), 87 FR 13625, Federal Register 10 March 2022 | in force 8 Mar 2022 | page; **verified by the human** (Checkpoint 5 answers) |
| origin rule (Kazakh CPC crude not banned), US | Kazakh crude through CPC = supply unit INL_KAZ, never banned; the ban applies only to crude of Russian origin (BACI exporter RUS) | — | Q: "Does Executive Order (E.O.) 14066 prohibit dealing in Kazakh-origin crude oil of the Caspian Pipeline Consortium ("CPC")?" A: "No." (E.O. 14066 covers products of Russian origin; CPC crude carries a certificate of Kazakh origin) | [OFAC FAQ 1020](https://ofac.treasury.gov/faqs/1020) | released 8 Mar 2022, updated 18 Mar 2022 | page. Test: `test_sanctions_spare_kazakh_cpc_crude` |
| origin rule, EU | not banned (same rule) | — | Art. 3m(3)(c): exempts seaborne crude that originates in a third country and is only loaded in, departing from or transiting through Russia, provided both its origin and its owner are non-Russian; the Commission FAQ names Kazakhstan as an example. The owner condition is not modeled | Regulation (EU) No 833/2014, Art. 3m(3)(c), inserted by Regulation (EU) 2022/879; European Commission FAQ on Art. 3m | FAQ as of 2 Aug 2023 | **verified by the human** (Checkpoint 5 follow-up) |
| origin rule, UK | not banned in the model; legal treatment **uncertain** | — | reg. 46Z4 of SI 2019/855 bans oil "consigned from Russia" (on its face covers CPC loadings); a UK proposal to exempt CPC Blend with at most 15% Russian content; General Licence INT/2026/9247168 (Transneft dealings for Kazakh-origin crude only loaded in or transiting Russia) is issued under the financial-sanctions regulations, not the import ban | Argus, 22 May 2025; UK General Licence INT/2026/9247168 | licence issued 19 Mar 2026, expires 18 Mar 2028 | reported by the human (Checkpoint 5 follow-up); not read by us |
| (comparison) CPC crude to the UK | about 24,000 b/d (≈ 1.2 Mt/yr at 7.33 bbl/t); BACI 2024 Kazakh crude to the UK: 0.39 Mt (0.50 Mt scaled), 0.6% of Kazakh crude exports | barrels per day; Mt | — | Argus (reported by the human); `data/processed/demand_countries.csv` (KAZ → GBR, HS 2709) | early 2025; 2024 | reported by the human; file |
| switching.sanctions.importers (CAN) | Canada | — | s. 3.5(1) and Schedule 5, item 1 (HS 2709) | [SOR/2022-52](https://gazette.gc.ca/rp-pr/p2/2022/2022-03-30/html/sor-dors52-eng.html), Canada Gazette Part II, Vol. 156, No. 7 | registered and in force 10 Mar 2022 | page |
| (not included) Japan | no ban in the model | — | only a 2022 commitment to phase out Russian oil "in principle", Sakhalin-2 exempt; Russian crude bought again in 2026 | S&P Global Commodity Insights, 9 June 2025; The Moscow Times, 2 May 2026 | 2025–2026 | search summary |
| switching.calibration.margin_usd_per_t | 0.01 | USD per tonne | — | ours (SPEC §4d.8: numerical tie-break) | — | **ASSUMPTION** (listed at Checkpoint 5) |
| calibrated pair terms t_ij | 274 nonzero of 1,123 unit pairs; Σ\|t\| = 2,640 USD/t; tonne-weighted mean \|t\| 2.55 USD/t (`outputs/tables/switching_calibration.csv`) | USD per tonne | — | inverse optimization (SPEC §4d.8, docs/model.md §3.3) | 2024 | computed |

