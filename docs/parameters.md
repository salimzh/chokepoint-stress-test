# Parameters and their sources

One row per parameter in `config.yaml` that sets a number in the model. Columns:

- **Value used**: the value in `config.yaml`.
- **Exact number found**: the figure as it appears in the source, before any conversion.
- **Date**: the date (or period) the figure refers to. All pages were accessed on 2026-12-05.
- **How read**:
  - **page**: read on the source page or document itself.
  - **search summary**: only seen in a search-engine summary. The page refused automated access (HTTP 403) and was not read. These figures must be checked by hand.
  - **ASSUMPTION**: no source; varied in the sensitivity analysis (SPEC §4.8, `outputs/tables/sensitivity.csv`).
  - **computed**: computed by the project's code from the data.

Annual averages are used where a free source has them (tolls, cargo tonnage, container weights). The freight rates are single days in 2023. The Baltic Exchange and Clarksons publish annual averages of these routes, but only to subscribers, so the rates stay ASSUMPTION ranges (human decision after Checkpoint 3).

## 1. Shipping cost per tonne per nautical mile (`costs.shipping_cost_per_tonne_nm`)

Rate per nm = freight rate on a benchmark route (USD/t) / length of that route (searoute, nm). The value used is the midpoint of the range. The range ends are in `costs.shipping_cost_range_per_tonne_nm` and are used in 4.8.

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| dry_bulk (midpoint) | 0.0022 (range 0.00198–0.00272) | USD per t per nm | mean of the C5 midpoint 0.00239 and C3 0.00198 | computed from the 3 rows below | 2023 | computed; **ASSUMPTION** range |
| C5 Capesize, Port Hedland → Qingdao (3,531 nm) | 0.00205–0.00272 | USD per t per nm | "7.25 USD/t" (late Aug 2023) and "9.60 USD/t" (19 Sep 2023) | [Argus, "Pacific Capesize rates hit 2023 high"](https://www.argusmedia.com/en/news-and-insights/latest-market-news/2490732-pacific-capesize-rates-hit-2023-high) | Aug–Sep 2023 (single days) | search summary |
| C3 Capesize, Tubarão → Qingdao (11,137 nm) | 0.00198 | USD per t per nm | "22 USD/t" | same Argus article | 19 Sep 2023 (single day) | search summary |
| (dropped) C3 bid | not used | USD/t | "19.5" | [S&P Global Platts Dry Freight Wire PDF](https://www.spglobal.com/platts/plattscontent/_assets/_files/en/productsservices/market-reports/dry-freight-wire-030818.pdf) | not confirmed (the file name suggests 2018) | search summary; dropped because its date could not be confirmed |
| liquid_bulk (midpoint) | 0.0027 (range 0.00188–0.00358) | USD per t per nm | range 11.0–20.9 USD/t on TD3C Ras Tanura → Ningbo (5,844 nm) | computed from the 2 rows below | 2023 | computed; **ASSUMPTION** range |
| VLCC TD3C, Middle East Gulf → China | 0.00188–0.00358 | USD/t | "20.91 USD/t" on 21 Jun 2023, "having surged 90% since the start of June" (so about 11.0 USD/t at the start of June = 20.91 / 1.9) | [S&P Global Commodity Insights, "Global VLCC freight points downward as Saudi crude production cuts bite"](https://www.spglobal.com/commodity-insights/en/news-research/latest-news/crude-oil/062223-global-vlcc-freight-points-downward-as-saudi-crude-production-cuts-bite-sources) | 1–21 Jun 2023 (single days) | search summary |
| VLCC Ras Tanura → Ningbo, 270 kt (check) | inside the range | USD/t | "WS 54.00" = "14.22" USD/t | [Argus Tanker Freight sample report](https://view.argusmedia.com/rs/584-BUW-606/images/PRO-sample-report-Argus_Tanker_Freight-102523.pdf?version=0) | 25 Oct 2023 (single day) | page |
| general (midpoint) | 0.0047 (range 0.00432–0.00502) | USD per t per nm | 52.2–59.6 USD/t on Shanghai → Rotterdam (10,514 nm), minus the Suez toll of 6.79 USD/t = 45.4–52.8 USD/t | computed from the 4 rows below | 2023 | computed; **ASSUMPTION** range |
| Drewry WCI Shanghai → Rotterdam, low end | 1,027 USD per 40 ft | USD per FEU | "1,027" | [AJOT, Drewry World Container Index, 5 Oct](https://www.ajot.com/news/drewry-world-container-index-05-oct) | 5 Oct 2023 (single day) | search summary |
| Drewry WCI Shanghai → Rotterdam, high end | 1,171 USD per 40 ft | USD per FEU | "1,171" | [AJOT, Drewry World Container Index, November 30th](https://www.ajot.com/news/drewry-world-container-index-november-30th) | 30 Nov 2023 (single day; before the Red Sea attacks) | search summary |
| Tonnes per loaded TEU | 9.83 (19.66 per 40 ft) | t per TEU | 772.4 Mt of goods in large containers (EU27) | [Eurostat API, table mar_mg_am_cwhc](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/mar_mg_am_cwhc?format=JSON&lang=EN&time=2023) | calendar 2023 (annual) | page (API) |
| Loaded TEU (denominator of the row above) | 78.59 M | TEU | 96.68 M TEU in total, 18.09 M of them empty | [Eurostat API, table mar_mg_am_cvh](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/mar_mg_am_cvh?format=JSON&lang=EN&time=2023) | calendar 2023 (annual) | page (API) |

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
| scale factor s | 1.1791 | — | observed 3,858 Mt / modeled 3,272 Mt (Malacca + Suez + Panama) | computed (SPEC §3.4) | pre-crisis window | computed, **in-sample** |
| Panama friction f | 4.61 | USD/t on every route through Panama | modeled baseline Panama flow 319.8 Mt vs target 321.7 Mt | computed by bisection (SPEC §3.7) | pre-crisis window | computed, **in-sample** |
| calibration.panama_friction search interval, tolerance, steps | [0, 100], 0.5 Mt, 40 | USD/t, Mt, steps | — | — | — | **ASSUMPTION** |

s and f are the only numbers fitted to data, and both are fitted to the pre-crisis baseline only. The 2024 Red Sea and 2026 Hormuz / Bab-el-Mandeb validations use no fitted number, so they are out-of-sample tests. The LP flow moves in steps, so f stops at the closest step: 319.8 Mt, 1.9 Mt below the target.

## 6. Demand

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| quantity_cleaning.low_ratio | 0.2 | × reference unit value | — | human decision after Checkpoint 3 (band 0.2×–5×; only the lower side applied, see `config.yaml`) | — | human decision |
| quantity_cleaning.min_tonnes | 1,000,000 | t per flow | — | — | — | **ASSUMPTION** |
| not_seaborne | ["2716"] (electricity) | HS code | — | human decision after Checkpoint 3 | — | **ASSUMPTION** (accepted) |
| energy_reporting | ["27"] | HS prefix | — | human decision after Checkpoint 3 | — | human decision |
| commodity_classes, dry-bulk refinements | 13 HS codes (see `config.yaml`) | — | — | — | — | **ASSUMPTION** |
| Country split weights (USA, CAN, RUS, CHN, IND, MEX, SAU, ARE, FRA) | `data/processed/country_to_region.csv` | share of the country's port tonnes | 2024 port export / import tonnes | [IMF PortWatch, Daily Ports Data](https://portwatch.imf.org/) | 2024 (annual) | page (API) |

## 7. Scenarios and sensitivity

| Parameter | Value used | Unit | Exact number found | Source | Date | How read |
|---|---|---|---|---|---|---|
| incidence.exporter_share | 0.5 | share of a pair's cost change | — | SPEC.md §4.6 default | — | **ASSUMPTION** |
| sensitivity.factor | 0.5 | ± share | — | SPEC.md §4.8 | — | SPEC |
| sensitivity.percentile_cap | 100 | percentile | 99 × 1.5 = 148.5 is not a percentile | — | — | **ASSUMPTION** |
| validation_2026.compare | Hormuz, Bab-el-Mandeb, Suez, Cape, Malacca | — | — | — | — | **ASSUMPTION** |
