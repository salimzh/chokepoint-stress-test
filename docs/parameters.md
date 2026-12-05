# Parameters and their sources

One row per parameter in `config.yaml` that sets a number in the model. Columns:

- **Value used**: the value in `config.yaml`.
- **Exact number found**: the figure as it appears in the source, before any conversion.
- **Date**: the date (or period) the figure refers to. All pages were accessed on 2026-12-05.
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
| costs.lost_trade_factor | 0.5 | share of cargo value per unserved tonne | — | SPEC.md §3.2 default | — | **ASSUMPTION** |
| routing.speed_knots | 14 | knots | — | SPEC.md §3.2 default | — | **ASSUMPTION** |

## 5. Capacities, scale factor and Panama friction

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| capacity.percentile | 99 | percentile of daily tonnes | — | SPEC.md §3.4 default | — | **ASSUMPTION** |
| capacity window | 2019-01-01 to 2023-10-31 | dates | — | SPEC.md §3.4 | — | SPEC |
| capacity.field | PortWatch `capacity` | t per day | daily estimated cargo tonnes | [IMF PortWatch, Daily Chokepoints Data](https://portwatch.imf.org/) | 2019-01-01 to 2026-11-29 | page (API, cached in data/raw/) |
| scale factor s | 1.2356 | — | observed 3,858 Mt / modeled 3,122 Mt (Malacca + Suez + Panama; pipelines kept at their capacity, so s is found by repeating s ← s × observed / modeled) | computed (SPEC §3.4) | pre-crisis window | computed, **in-sample** |
| Panama friction f | 2.64 | USD/t on every route through Panama | modeled baseline Panama flow 322.6 Mt vs target 321.7 Mt | computed by bisection (SPEC §3.7) | pre-crisis window | computed, **in-sample** |
| calibration.panama_friction search interval, tolerance, steps | [0, 100], 0.5 Mt, 40 | USD/t, Mt, steps | — | — | — | **ASSUMPTION** |

s and f are the only numbers fitted to data, and both are fitted to the pre-crisis baseline only. The 2024 Red Sea and 2026 Hormuz / Bab-el-Mandeb validations use no fitted number, so they are out-of-sample tests. The LP flow moves in steps, so f stops at the closest step: 322.6 Mt, 0.9 Mt above the target.

## 6. Demand

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| quantity_cleaning.low_ratio | 0.2 | × reference unit value | — | human decision after Checkpoint 3 (band 0.2×–5×; only the lower side applied, see `config.yaml`) | — | human decision |
| quantity_cleaning.min_tonnes | 1,000,000 | t per flow | — | — | — | **ASSUMPTION** |
| not_seaborne | ["2716", "71"] (electricity; precious stones, metals, jewellery) | HS code | HS 71: 0.58 Mt but 0.735 tn USD of kept demand (4.9% of value) | human decision after Checkpoint 3 (2716) and Checkpoint 4 (71: travels by air) | — | **ASSUMPTION** (2716, accepted) / human decision (71) |
| energy_reporting | ["27"] | HS prefix | — | human decision after Checkpoint 3 | — | human decision |
| land_pairs.continental_europe | MDA, BLR, ALB, BIH, MNE, MKD, SRB, CHE, NOR (+ the EU members of land_pairs.eu) | ISO3 | removes 408 more sea country pairs: 63.7 Mt, 182.6 bn USD (BACI, before s), e.g. NOR → POL 13.4 Mt, NOR → ITA 5.4 Mt; kept demand 10.14 bn t, 13.96 tn USD. Ukraine removed from the list after the Checkpoint 4b follow-ups (58 pairs, 50.6 Mt back in the model, e.g. UKR → ESP 12.8 Mt). Norway kept for now: NOR → POL is 78% crude oil (HS 2709, 10.43 Mt) and only 1.5% gas (HS 2711, 0.20 Mt) in BACI 2024 — not mainly Baltic Pipe gas; reported to the human | human decision after Checkpoint 4b; Ukraine removed and Norway kept by human decision after the Checkpoint 4b follow-ups (the Western Balkans list is ours; BACI has no Kosovo code) | — | **ASSUMPTION** (human decision) |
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
| incidence.provisional | KAZ, KGZ, TJK, TKM, UZB, ARM | ISO3 | — | human decision after Checkpoint 4b (until Phase 4c is done) | — | human decision |
| sensitivity.lost_trade_factors | 0.25, 0.75, 1.0 | — | — | SPEC §4.8 (±50%) + human decision after Checkpoint 4 (1.0) | — | SPEC / human decision |
| sensitivity.factor | 0.5 | ± share | also applied to each class's freight rate (×0.5 / ×1.5 of the central value), in addition to the sourced [low, high] range | SPEC.md §4.8; per-class freight runs by human decision after the Checkpoint 4b follow-ups | — | SPEC / human decision |
| sensitivity.percentile_cap | 100 | percentile | 99 × 1.5 = 148.5 is not a percentile | — | — | **ASSUMPTION** |
| validation_2026.compare | Hormuz, Bab-el-Mandeb, Suez, Cape, Southeast Asian straits | — | — | — | — | **ASSUMPTION** |

## 8. Exchange rates (`currency`)

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| currency.kzt_per_usd_2025 | 521.59 | KZT per USD | row "1 US DOLLAR", column "2025": "521.59"; note in the file: "The average exchange rate for the period is calculated as the arithmetic average for the working days of the period." | [National Bank of Kazakhstan, "Official exchange rates, 2025"](https://nationalbank.kz/file/download/115791), linked from ["Official Foreign Exchange Rates on average for the period"](https://nationalbank.kz/en/news/oficialnye-kursy) (file published 05.01.2026) | calendar 2025 (average of working days) | file (cached at `data/raw/nbk/official_rates_average_2025.xlsx`) |
| (check) NBK macroeconomic survey | not used | KZT per USD | "521.6" in the 2025 column of the table "USD/KZT exchange rate, average for the year" | [National Bank of Kazakhstan, Macroeconomic survey (November 2026 results)](https://nationalbank.kz/en/news/macrosurvey/rubrics/2210) | 2025 | page |
