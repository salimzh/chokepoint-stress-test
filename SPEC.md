# Chokepoint Stress-Test — Project Specification

## 0. Research goal

**Research question.** What is the economic value of each major maritime chokepoint, and how are the costs of closures distributed across countries? We build a transparent network-optimization (linear programming) model of global seaborne trade, validate it on the 2023–24 Red Sea crisis and the 2026 Hormuz / Bab-el-Mandeb disruptions, and publish an interactive tool.

**Deliverables**
1. Reproducible Python pipeline (raw data → results with one command).
2. Path-based multicommodity-flow LP with shadow prices (duals) for chokepoint capacity.
3. Validation: "model vs. reality" on real disruptions (IMF PortWatch data).
4. Scenario results: closure value per chokepoint, value curves, country incidence.
5. Streamlit web app (interactive stress test).
6. Figures, tables and a math write-up for the paper.

**Closest prior work (to cite, not to copy):** Verschuur, Koks & Hall (2022), "Ports' criticality in international trade and global supply-chains", Nature Communications 13:4351. Our contribution: (a) chokepoint valuation via LP duality and capacity "value curves", (b) validation on 2023–2026 disruptions, (c) open interactive tool.

---

## 1. Rules for the coding agent (read first, follow always)

1. **Work phase by phase.** Do only the phase you are asked to do. At the end of each phase, STOP and print the checkpoint summary. Wait for human approval before continuing.
2. **Never fabricate data.** If a download or API call fails, stop and report the exact error. Do not create synthetic or placeholder data unless the human explicitly asks; if ever used, put `SYNTHETIC` in the file name.
3. **All parameters live in `config.yaml`**, each with a comment: either a source (URL / document) or the word `ASSUMPTION`.
4. **Code must be readable by high-school students learning operations research.** Short functions, clear names, docstrings explaining the *math* of each step.
5. **Stack:** Python 3.11, pandas, numpy, requests, pyyaml, searoute, scipy (`linprog`, `method="highs"`), matplotlib, streamlit, pydeck, pytest. Ask before adding other heavy dependencies. Exact versions are pinned in `requirements.txt` (environment actually used: Python 3.12, human decision 2026-12-05, because 3.11 was not installed).
6. **Cache everything.** Raw downloads go to `data/raw/`; never re-download if the file exists.
7. **Git:** commit after each phase with a clear message.
8. **When uncertain about a modeling choice, ask** instead of guessing. List open questions at each checkpoint.

---

## 2. Repository structure

```
chokepoint-stress-test/
├── SPEC.md                 # this file
├── README.md
├── config.yaml             # all parameters with sources/assumptions
├── regions.yaml            # maritime regions + representative ports
├── run_all.py              # reproduces everything from raw data
├── data/
│   ├── raw/                # untouched downloads (cached)
│   └── processed/          # clean CSVs used by the model and app
├── src/
│   ├── download_portwatch.py
│   ├── download_baci.py
│   ├── download_gdp.py
│   ├── regions.py          # regions + country→region mapping
│   ├── routes.py           # candidate route generation with searoute
│   ├── demand.py           # BACI → region-pair demand
│   ├── model.py            # LP build + solve + duals
│   ├── scenarios.py        # closures, value curves, combined scenarios
│   ├── validate.py         # model vs PortWatch reality
│   └── incidence.py        # costs by country
├── app/streamlit_app.py
├── tests/
├── outputs/figures/  outputs/tables/
└── docs/
    ├── data_dictionary.md
    └── model.md            # full math formulation (LaTeX)
```

---

## 3. Phase 1 — Data

### 1.1 IMF PortWatch (chokepoints)
- **Chokepoint list/metadata:** ArcGIS FeatureServer `PortWatch_chokepoints_database`
  (`https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_chokepoints_database/FeatureServer/0/query?where=1%3D1&outFields=*&f=json`).
- **Daily data:** `Daily_Chokepoints_Data`
  (`https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query?where=1%3D1&outFields=*&f=json`).
  The API returns max 1000 records per request → paginate with `resultOffset` and `resultRecordCount=1000` until no more records.
- Save raw pages to `data/raw/portwatch/` and a clean `data/processed/chokepoints_daily.csv`.
- **Inspect the real field names and document them** in `docs/data_dictionary.md` (do not assume names).
- Required citation (put in README and app footer): "Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org)."

### 1.2 CEPII BACI (bilateral trade)
- Latest BACI release (HS17 or HS22), **only the most recent full year**.
- Columns: `t` (year), `i` (exporter), `j` (importer), `k` (HS6 product), `v` (value, thousand USD), `q` (quantity, metric tons). Also download the country-codes file.
- If automated download fails, STOP and ask the human to download the zip manually into `data/raw/baci/`.

### 1.3 GDP
- World Bank API, indicator `NY.GDP.MKTP.CD`, latest available year → `data/processed/gdp.csv`.

### ✅ Checkpoint 1 — print:
- PortWatch: number of rows, date range, the full list of chokepoints with IDs and names, field names.
- BACI: year, number of rows, world total value (USD) and tonnes, % of rows with missing `q`.
- GDP: number of countries, year.

---

## 4. Phase 2 — Regions and candidate routes

### 2.1 Regions (`regions.yaml`)
~28 maritime regions, each represented by one port (approximate coordinates; searoute snaps land points to the sea). Starting list:

| Code | Port | Lat | Lon | Note |
|---|---|---|---|---|
| CN_N | Qingdao | 36.07 | 120.32 | |
| CN_E | Shanghai (Yangshan) | 30.63 | 122.07 | |
| CN_S | Shenzhen | 22.48 | 113.88 | |
| JP | Yokohama | 35.45 | 139.65 | |
| KR | Busan | 35.08 | 129.05 | |
| SEA | Laem Chabang | 13.08 | 100.88 | |
| ID | Tanjung Priok | -6.10 | 106.88 | |
| IN_W | Nhava Sheva | 18.95 | 72.95 | |
| IN_E | Chennai | 13.10 | 80.30 | |
| GULF | Jebel Ali | 25.01 | 55.06 | **must be inside Hormuz** |
| OMAN | Fujairah | 25.12 | 56.36 | outside Hormuz |
| REDSEA | Jeddah | 21.48 | 39.17 | between Suez and Bab-el-Mandeb |
| EAF | Mombasa | -4.07 | 39.67 | |
| ZA | Durban | -29.87 | 31.03 | |
| WAF | Lagos | 6.43 | 3.40 | |
| MED_E | Piraeus | 37.94 | 23.62 | |
| MED_W | Valencia | 39.44 | -0.32 | |
| EU_N | Rotterdam | 51.95 | 4.05 | |
| BALTIC | Gdansk | 54.40 | 18.67 | |
| BLACK | Constanta | 44.17 | 28.65 | **behind Bosporus** |
| US_E | New York | 40.67 | -74.04 | |
| US_G | Houston | 29.73 | -95.27 | |
| US_W | Los Angeles | 33.73 | -118.26 | |
| CARIB | Colón | 9.36 | -79.90 | Atlantic side of Panama |
| MX_W | Manzanillo (MX) | 19.05 | -104.32 | |
| SA_E | Santos | -23.98 | -46.30 | |
| SA_W | Callao | -12.05 | -77.15 | |
| OCE | Sydney | -33.86 | 151.20 | |

Sanity checks: Jebel Ali→Rotterdam must pass `ormuz`; Constanta→Valencia must pass `bosporus`; Shanghai→Rotterdam shortest must pass `malacca`, `babalmandab`, `suez`, `gibraltar`. Report any failures.

### 2.2 Country → region mapping (`data/processed/country_to_region.csv`)
- Columns: `iso3, region, weight, landlocked, note`.
  - Changed by human decision after the demand summary (Phase 3): `weight` is replaced by `weight_export` and `weight_import`. For split countries they are the region's shares of the country's 2024 PortWatch port export / import tonnes; for all other countries both are 1.
- One region per country by default (main seaport). Large multi-coast countries may be split with weights summing to 1 (e.g., USA: US_E / US_G / US_W; Canada; Russia; China) — weights are `ASSUMPTION` in config and must be documented.
- Landlocked countries → their main gateway region; `landlocked=True`; explain in `note`.

### 2.3 Candidate routes (`data/processed/routes.csv`)
For each ordered region pair (o, d), o ≠ d:
1. r0 = `searoute(o, d, restrictions=['northwest'], return_passages=True)`.
2. For each passage p traversed by r0: route with restrictions `['northwest', p]`.
3. Depth 2: for each route from step 2, also restrict one more of its passages.
   - Added by human decision at Checkpoint 2: for Asia–Europe pairs (both directions) also add the route with restrictions `['northwest', 'suez', 'sunda', 'panama']` (Cape of Good Hope through Malacca), which the depth-2 search misses for some pairs. Region lists in `config.yaml → routing.cape_via_malacca`.
4. Deduplicate by passage set; keep max 8 routes per pair.
5. Store: `o, d, route_id, length_nm, passages (semicolon-separated), sail_days` (speed from config).

**Capacitated chokepoints in the model:** `suez, babalmandab, ormuz, panama, malacca, gibraltar, bosporus`.
Also record `south_africa` (Cape of Good Hope) and `sunda` transits (uncapacitated; used for validation).
Map searoute passage names → PortWatch chokepoint IDs in `config.yaml` (document the mapping).
- Added by human decision after Checkpoint 3 (2026-12-05): searoute `sunda` is compared with PortWatch **Sunda + Lombok combined** (chokepoint19 + chokepoint15, tonnes summed) for validation and reporting, because searoute sends Indian Ocean ↔ East Asia trade through Sunda where large ships really use Lombok. searoute `chili` (Magellan Strait, PortWatch chokepoint21) is reporting only and labelled **"Cape Horn / Magellan (searoute chili)"**.

### ✅ Checkpoint 2 — print/plot:
- Number of pairs, routes-per-pair histogram, any pair with no route.
- 5 sample routes with their passages and lengths.
- A map with ~10 routes (e.g., Shanghai→Rotterdam via Suez vs via Cape) saved to `outputs/figures/route_check.png`.

---

## 5. Phase 3 — Demand, costs, LP model

### 3.1 Demand (`data/processed/demand.csv`)
- Aggregate BACI to region pairs k = (o, d): tonnes `d_k`, value `V_k` (USD), value per tonne `V_k / d_k`.
- Apply country weights from 2.2.
- Drop intra-region pairs. Drop pairs listed in `config.yaml → land_pairs` (trade mostly by land/pipeline; `ASSUMPTION`, documented).
  - Added by human decision at Checkpoint 2: `land_pairs` = country pairs that share a land border (CEPII Gravity `contig` = 1), intra-EU pairs and intra-EAEU pairs (RUS, KAZ, BLR, KGZ, ARM). Applied at country level, before the region weights. Report the share of BACI tonnes and value removed by each rule.
  - Added by human decision after the demand summary: `land_pairs.sea_exceptions` keeps IND–CHN and CHN–PAK (both directions; Himalayan border, port-to-port bulk trade). Split countries use EXPORT weights for their exports and IMPORT weights for their imports (see 2.2).
  - Added by human decision after Checkpoint 4b (2026-12-05), **continental Europe** (`land_pairs.continental_europe`, `ASSUMPTION`): trade among Moldova, Ukraine, Belarus, the Western Balkans (Albania, Bosnia and Herzegovina, Montenegro, North Macedonia, Serbia; BACI has no separate Kosovo code), Switzerland, Norway and the EU members is land trade and is dropped. Report its effect (tonnes removed, largest pairs).
  - Changed by human decision after the Checkpoint 4b follow-ups (2026-12-06):
    - **Ukraine is removed** from the continental-Europe list. Its trade with non-neighbouring EU countries is mainly seaborne via the Black Sea and the Bosporus; its trade with neighbours is already dropped by the land-border rule.
    - **Norway was kept at first.** Check asked for by the human: if Norway → Poland is mainly HS 2711 (pipeline gas via Baltic Pipe), keep the rule; otherwise report it. Result (BACI 2024): Norway → Poland is 13.36 Mt, of which HS 2709 crude oil 10.43 Mt (78%), HS 2517 1.57 Mt and HS 2711 only 0.20 Mt (1.5%). So it is not mainly pipeline gas.
  - Changed by human decision before Phase 4c (2026-12-06): **Norway is removed** from the continental-Europe list, by the same logic as Ukraine: 78% of Norway → Poland is crude oil carried by tanker. The list is now **Moldova, Belarus, the Western Balkans, Switzerland and the EU members** (`config.yaml → land_pairs.continental_europe`).
  - Added in Phase 4c, **approved at the Checkpoint 4c review (2026-12-06)**: **Central Asia with China or Russia** (`land_pairs.central_asia`). Trade of KAZ, UZB, KGZ, TJK or TKM with CHN or RUS is land trade and is dropped. This implements "Trade with China, Russia and neighbours stays excluded" of `docs/central_asia_gateways.md` §2.1.
    - Before, the border and EAEU rules already dropped KAZ–CHN, KGZ–CHN, TJK–CHN, KAZ–RUS and KGZ–RUS. The new rule adds UZB–CHN, TKM–CHN, UZB–RUS, TJK–RUS and TKM–RUS.
    - Size: 16 country pairs with trade; 0.72% of world tonnes; 0.24% removed by this rule alone. The largest is TKM → CHN, 19.0 Mt, 99% HS 27: pipeline gas through the Central Asia–China pipeline.
- Missing `q`: impute with median value-per-tonne of the same HS2 chapter; report the share imputed.
- Report % of world tonnes and value kept in the model.
- Added by human decision after Checkpoint 3 (2026-12-05), **quantity outliers** (`config.yaml → quantity_cleaning`): a BACI flow with reported q ≥ 1 Mt (`ASSUMPTION`) whose unit value is below 0.2 × the tonne-weighted median unit value of the other flows of the same HS6 product gets q = value / that median. Applied before the imputation. The human suggested the band 0.2×–5×; only the lower side is applied, and only to flows ≥ 1 Mt, because the literal two-sided rule on all flows cuts real cheap bulk (e.g. Guinea → China bauxite) and inflates valuable goods in mixed HS6 codes (documented in `config.yaml`). Report the flows changed and the effect on demand.
- Added by human decision after Checkpoint 3 (2026-12-05), **energy for reporting**: energy = all HS 27 except electricity (2716), including coal and petroleum coke, whatever the physical class. `demand.csv` gets a column `energy` (True/False). Physical classes (§3.6) stay as they are for ships and costs.

### 3.2 Route cost per tonne
```
c[k,r] = shipping_cost_per_tonne_nm * length_nm[r]
       + sum(toll[p] for p in passages[r])
       + (V_k / d_k) * holding_rate_per_day * sail_days[r]
```
Defaults in `config.yaml` (all flagged `ASSUMPTION` until the human replaces them with sourced values):
- `shipping_cost_per_tonne_nm: 0.004` (USD)
- `toll_per_tonne: {suez: 7, panama: 7}` (USD)
- `holding_rate_per_day: 0.00025` (≈ 9%/year cost of capital on cargo value)
- `speed_knots: 14`
- `lost_trade_factor: 0.5` (penalty per unserved tonne = factor × value per tonne)
  - Changed by human decision at the Checkpoint 4c review (2026-12-06), for **all** pairs: **revealed-preference floor**
    `P[k] = c_min[k] + lost_trade_factor × value per tonne[k]`,
    where `c_min[k]` = the cost of the cheapest route of pair k at baseline (all routes open; it is the route cost `c[k,r]` the LP minimises, so canal tolls, Panama friction, pipeline tariffs and land legs are included). Rationale: trade observed at baseline must be worth at least its baseline delivery cost. Report the baseline unserved tonnes (they should be close to 0) and compare Kazakh coal via Russian ports with the observed 11.7 Mt. The sensitivity runs keep `lost_trade_factor` 0.25 / 0.5 / 0.75 / 1.0 (§4.8).
- Changed by human decision after Checkpoint 3 (2026-12-05): `shipping_cost_per_tonne_nm` is set per commodity class (§3.6) from public freight-rate data; `toll_per_tonne` = official toll revenue / official cargo tonnage of each canal (Suez 6.79, Panama 11.53 USD/t). Every value has its source in `config.yaml`; values without a source stay `ASSUMPTION` and enter the 4.8 sensitivity analysis. Modeled toll revenue is compared with the official Suez and Panama revenue.
  - Corrected in Phase 4: the Checkpoint 3 values (5.67 and 6.45) divided by the canals' ship-size tonnages (Suez net tonnage, Panama PC/UMS) instead of cargo tonnes.
  - Added by human decision after Checkpoint 3: the toll revenue comparison is a **sanity check only**. It is not a calibration target. Report next to it the gap between the canal authorities' cargo tonnage and PortWatch tonnage (the two data sources do not agree).
  - Every parameter, the exact number found, its source, its date and whether it was read on the page or only in a search summary: `docs/parameters.md`.
  - Changed by human decision after Checkpoint 4 (2026-12-05):
    - **Liquid bulk:** the central value uses the VLCC five-year average of 11.74 USD/t (Platts, 21 June 2023, same article). The 20.91 USD/t spot rate of that day was near a peak and is now the upper bound of the sensitivity range.
    - **Drewry WCI:** the figures used (1,027 and 1,171 USD/FEU) are the single route Shanghai → Rotterdam. The composite index on the same AJOT pages is 1,389.5 (5 Oct 2023) and 1,382 (30 Nov 2023). Both are documented as verified on the page by the human.
    - **Capesize (Argus):** the human will verify it.
  - Changed by human decision after Checkpoint 4b (2026-12-05): the **composite WCI** is the central global container rate and the Shanghai → Rotterdam values are the lower bound (all four figures verified by the human). Both are converted the same way: USD per FEU / 19.66 t, minus the Suez toll, / 10,514 nm (`ASSUMPTION`: the composite, a mix of 8 routes, is treated as the rate of a voyage of the Shanghai → Rotterdam length). Central 0.00606, lower 0.00467 USD per t-nm. Upper bound: the composite on its higher date, 0.00608 (`ASSUMPTION`: no higher sourced pre-crisis figure). Argus Capesize is still pending the human's manual check.

### 3.3 LP (path-based multicommodity flow)
Variables: `x[k,r] ≥ 0` tonnes of pair k on route r; `u[k] ≥ 0` unserved tonnes.

```
minimize    Σ_k Σ_r c[k,r] x[k,r]  +  Σ_k P[k] u[k]
subject to  Σ_r x[k,r] + u[k] = d[k]                       for all k   (demand)
            Σ_{(k,r): c ∈ passages(r)} x[k,r] ≤ Cap[c]       for all capacitated c
            x, u ≥ 0
P[k] = lost_trade_factor * V_k / d_k
```
- Solve with `scipy.optimize.linprog(method="highs")` using sparse matrices.
- Duals: `res.ineqlin.marginals` are ∂(objective)/∂(b_ub) and are ≤ 0 for "≤" constraints in a minimization. **Shadow price of chokepoint c = −res.ineqlin.marginals[c]** (USD per extra tonne of annual capacity). Explain this sign convention in a code comment.
- Note: at baseline most capacities are not binding → shadow prices are 0. This is expected. Value appears in stress scenarios (Phase 4).
- Added by human decision at Checkpoint 2: **tolls are transfers.** For every solution report (i) shipper cost including tolls, (ii) real resource cost excluding tolls, (iii) toll revenue by canal (Suez → Egypt, Panama → Panama).

### 3.4 Capacities
- `Cap[c]` = percentile (config, default 99th) of daily PortWatch transit tonnage over the pre-crisis window 2019-01-01 → 2023-10-31, × 365.
- BACI tonnes and PortWatch tonnes measure different things → compute a scale factor `s` so that modeled baseline flow through Malacca + Suez + Panama ≈ observed annual tonnage; apply `s` to demand; report `s`.

### 3.5 Tests (`tests/test_model.py`)
1. LP is always feasible (thanks to `u`).
2. Closing a chokepoint that no used route crosses → Δ total cost = 0.
3. Total cost is non-increasing as any capacity increases.
4. All chokepoint shadow prices ≥ 0.
5. Σ_r x + u = d for every pair (within tolerance).

### 3.6 Commodity classes (added by human decision after Checkpoint 3, 2026-12-05)
- Split demand into 3 classes g by HS6 code (longest matching prefix in `config.yaml → commodity_classes`):
  - `liquid_bulk`: HS 27 (crude oil, petroleum products, LNG/LPG), except the codes listed under dry bulk.
  - `dry_bulk`: HS 25–26 (minerals, ores), 2701–2704 (coal, lignite, peat, coke), HS 10–12 (cereals, milling products, oilseeds), HS 31 (fertilizers). Refinements (`ASSUMPTION`, products usually carried by bulk carriers): petroleum coke 271311/271312, sugar 1701, residues and oilcake 2302–2306, wood chips and pellets 4401, pig iron 7201, direct-reduced iron 7203, ferrous scrap 7204, alumina 281820.
  - `general` (containerised and other general cargo): everything else.
  - Electricity (HS 2716) is not cargo and is dropped (`config.yaml → not_seaborne`, `ASSUMPTION`).
  - Added by human decision after Checkpoint 4 (2026-12-05): HS 71 (pearls, precious stones, precious metals, jewellery, coins) is dropped too (`not_seaborne`). It travels by air: 0.58 Mt but 0.735 trillion USD (4.9% of the value kept before the change), e.g. Kyrgyzstan → Switzerland gold at 14 million USD/t. Other high-value goods also travel by air but stay in the model (limitation, §8).
- Pairs become k = (o, d, g); `demand.csv` gets a `class` column. Imputation (3.1), land rules and region weights are unchanged.
- Per class: `shipping_cost_per_tonne_nm[g]`; value per tonne from BACI for each (o, d, g) (holding cost and penalty); `panama_eligible_share[g]` = share of the class's tonnes carried on ships that fit the Neopanamax locks.
- New LP rows (Panama ship size), for every k that has a route through Panama:
```
Σ_{r: panama ∈ passages(r)} x[k,r] ≤ panama_eligible_share[g(k)] × d[k]
```
  Their shadow prices (USD per extra eligible tonne) are reported with the capacity shadow prices. The scale factor s (3.4) is computed with these rows in place; they are proportional to demand, so s stays exact.
- Report results by class: tonnes through every chokepoint by class and costs by class (`outputs/tables/baseline_flows_by_class.csv`, `outputs/tables/baseline_costs_by_class.csv`). Energy = all HS 27 except electricity (§3.1, changed by human decision after Checkpoint 3); non-energy = everything else (needed for the Hormuz scenarios). Pairs become k = (o, d, g, energy).
- Test: tonnes through Panama of every k ≤ panama_eligible_share × d[k].

### 3.7 Panama friction (added by human decision after Checkpoint 3, 2026-12-05)
- One extra cost f (USD per tonne) on every route through Panama: waiting, slot reservation and draft costs that are not in the model. f counts as a real resource cost, not a toll (`ASSUMPTION`).
- f is chosen (bisection) so that the modeled **baseline** Panama flow ≈ the observed PortWatch flow (pre-crisis mean, 322 Mt/yr). s (§3.4) is recomputed for every trial value of f.
- **This is in-sample calibration on the baseline.** The 2024 (§4.1) and 2026 (§4.2) disruptions are not used to choose any number; they stay out-of-sample validation. No other chokepoint is calibrated.
- Report the value of f.
- Phase 4b: s is computed with the pipeline capacity rows of §3.8 in place. A pipeline row does not scale with demand, so s comes from a fixed-point iteration (s ← s × observed / modeled(s)) instead of one division.

### 3.8 Bypass pipelines (added by human decision after Checkpoint 4, 2026-12-05)
- Liquid bulk only (`config.yaml → pipelines`). Source: US EIA, *World Oil Transit Chokepoints*.
  - Changed by human decision after Checkpoint 4b (2026-12-05): **crude oil only (HS 2709)**, for all four pipelines. `demand.csv` gets a column `crude` (True/False, `config.yaml → crude_oil`); pairs become k = (o, d, class, energy, crude).
  - **Hormuz bypass:** Saudi East-West (GULF → REDSEA, Yanbu) and UAE Abu Dhabi pipeline (GULF → OMAN, Fujairah), combined capacity about 4.7 million b/d (one capacity row for the two). Iran Goreh–Jask (GULF → OMAN), about 0.3 million b/d.
  - **Suez bypass:** SUMED (REDSEA → MED_E), 2.5 million b/d.
- Capacity in tonnes per year = million b/d × 10⁶ × 365 / barrels per tonne. The factor 7.33 barrels per tonne is the standard crude oil factor (OPEC, JODI workshop 2019).
- EIA gives **total capacity, not spare capacity**. Part of it is used in normal times, and those exports are already in the baseline (Saudi exports from REDSEA, UAE exports from OMAN), so the bypass room is overstated. Documented in `docs/parameters.md`.
  - Decided by the human after Checkpoint 4b: keep the total EIA capacity and keep the pipelines available at baseline (Saudi Red Sea and UAE Fujairah exports are real). Report baseline use and spare capacity (= capacity − baseline use) of each capacity group explicitly → `outputs/tables/baseline_pipelines.csv`. Keep the ×0.5 and no-pipeline sensitivity runs (§4.8).
- A route may be sea leg → pipeline(s) → sea leg. It never crosses the chokepoint its pipeline bypasses. At most 2 pipelines in a row (`max_chain`, `ASSUMPTION`: East-West then SUMED). For the same pipelines and the same chokepoints crossed, only the shortest route is kept. The routes are in `data/processed/pipeline_routes.csv`.
- Cost of a pipeline route = sea legs (as any sea route) + tariff × number of pipelines used. Tariff = 5 USD/t per pipeline (`ASSUMPTION`, covers the tariff and the extra port handling). It is a real resource cost, not a transfer. Sensitivity ×0.5 / ×1.5 (§4.8).
- Each capacity group is one LP row, like a chokepoint (`pipeline_<group>`). Its shadow price is reported with the chokepoints.
- Test: only crude oil uses pipelines; no pipeline route crosses a bypassed chokepoint; pipeline flows ≤ capacity at baseline and with Hormuz and Suez closed.

### ✅ Checkpoint 3 — print/plot:
- Baseline total cost (USD), total unserved tonnes.
- Modeled vs observed annual tonnes per chokepoint (table + scatter, correlation) → `outputs/figures/baseline_fit.png`.
  - Added by human decision before Phase 4c (2026-12-06): a **second comparison for the Bosporus**, against its observed 2024 tonnes (`config.yaml → fit_second_reference`; columns `observed_2024_Mt`, `modeled_over_observed_2024` in `baseline_fit.csv`).
  - Why: demand is BACI 2024, but the 2019–23 mean includes years when Ukraine's sea exports were disrupted. The Bosporus fit is also a limitation (§8).
- Which capacity constraints bind; shadow prices.
- Solve time.

---

## 6. Phase 4 — Validation and scenarios

### 4.1 Validation A — Red Sea crisis
Set Bab-el-Mandeb capacity to its **observed 2024 average** (PortWatch). Compare predicted % change in annual tonnes at Suez, Bab-el-Mandeb and Cape of Good Hope (`south_africa`) vs observed % change (2024 vs pre-crisis baseline). Output table + bar chart "model vs reality" → `outputs/figures/validation_redsea.png`.
- Added by human decision after Checkpoint 3 (2026-12-05): Panama capacity is also set to its observed 2024 level (the 2023–24 Panama drought), and Panama is compared too.
- Changed by human decision after Checkpoint 4 (2026-12-05), for §4.1 and §4.2:
  - **Caps.** Primary method: **relative caps**, Cap = modeled baseline flow × (1 + observed % change). Robustness check: **absolute caps**, Cap = observed level in the window. Both are reported. The observed % change for the relative cap is measured against the pre-crisis window 2019-01 → 2023-10, the same window as the baseline calibration (`config.yaml → scenarios.cap_reference`, `ASSUMPTION`).
  - **Two reference windows.** Every observed change is reported against the 2019-01 → 2023-10 mean AND against Jan–Oct 2023 (the last pre-crisis months), to separate trade growth from rerouting. The error (model − observed, percentage points) is reported against both.
  - **Southeast Asian straits.** Malacca + Sunda + Lombok combined is the primary comparison (searoute `malacca` + `sunda`; PortWatch Malacca + Sunda + Lombok). The individual straits are secondary. Groups are defined in `config.yaml → passage_groups`. Limitation in §8.
  - Cost of each validation scenario (both cap methods) → `outputs/tables/validation_redsea_costs.csv` and `validation_2026_costs.csv`.

### 4.2 Validation B — 2026 disruptions
Hormuz capacity at observed level after 2026-03-02; then add Bab-el-Mandeb at observed level after 2026-07-20. Compare predicted vs observed changes; report unserved tonnes and value. → `outputs/figures/validation_2026.png`.
- Changed by human decision after Checkpoint 4 (2026-12-05): in stage 1 (2026-03-02 → 2026-07-19), Bab-el-Mandeb is also capped at its observed level in the same window (replicate actual conditions). Stage 2 runs 2026-07-20 → the last PortWatch day. Caps and reference windows as in §4.1.
- Added by human decision after Checkpoint 4b (2026-12-05), **general cap rule for §4.1 and §4.2**: in each validation window, every capacitated chokepoint whose observed change (against the cap reference window, 2019-01 → 2023-10) exceeds ±20% is also capped at its observed level, except the chokepoints being compared: Suez, Cape of Good Hope and the Southeast Asian straits (with their members Malacca and Sunda). Chokepoints named above (e.g. Panama in 2024, −15.5%) stay capped whatever their change. For an observed increase, the cap is only an upper limit (`config.yaml → scenarios.auto_cap`). In Validation B this adds the **Bosporus** to stage 2 (−48.4%).

### 4.3 Closure value
For each capacitated chokepoint: capacity = 0 → Δ total cost (USD), unserved tonnes and value. Ranked table → `outputs/tables/closure_value.csv`.
- Added by human decision after Checkpoint 4 (2026-12-05), for every closure (also §4.5):
  - **Decomposition** of the social cost change (real resource cost + lost trade, tolls excluded) into
    (a) **rerouting cost**: extra real resource cost of the trade still served (its real cost in the scenario − its baseline real cost per tonne × tonnes still served);
    (b) **value of lost trade**: penalty × extra unserved tonnes;
    (c) **saved shipping**: the baseline real cost no longer paid for the trade that is lost (negative).
    (a) + (b) + (c) = Δ social cost.
  - **Classification.** A closed chokepoint is **substitutable** when its average shadow price is close to the rerouting premium, and **non-substitutable** when it is close to the lost-trade penalty. The definitions are in `config.yaml`:
    - average shadow price = Δ total cost / baseline tonnes through it;
    - rerouting premium = extra shipper cost of all trade still served / tonnes of its trade still served;
    - penalty = tonne-weighted penalty of its trade.
    Operational rule (`ASSUMPTION`): substitutable when |ln(shadow / premium)| < |ln(shadow / penalty)|.
- Changed by human decision after Checkpoint 4b (2026-12-05): **lost-trade share rule.**
  - **Substitutability index** = net lost trade / Δ social cost, reported (0–100%) for every chokepoint and every scenario: closures, combined scenarios, validations and value-curve steps.
    - Net lost trade = value of lost trade − saved shipping, i.e. (b) + (c).
    - So rerouting cost + net lost trade = Δ social cost, and the index stays between 0 and 1 (`ASSUMPTION`: netting the saved shipping cost out of the lost trade).
  - A scenario is **non-substitutable** when the index > 0.5 (lost trade > 50% of the closure cost), substitutable otherwise.
  - The log rule above is kept only as a robustness note (column `classification_log_rule`).
  - Approved after the Checkpoint 4b follow-ups (2026-12-06): the netting of saved shipping, the clipping of the index to [0, 1] (an error if it is outside [−0.01, 1.01]; empty when Δ social cost < 1 million USD), and reporting the index for validations and value-curve steps. The netting formula is written out in `docs/model.md`.
  - Added by human decision after the Checkpoint 4b follow-ups (2026-12-06): a result is flagged **borderline** in every table (column `borderline`) when its index is within 5 percentage points of the 0.5 threshold (0.45 ≤ index ≤ 0.55; `config.yaml → classification.borderline_band`).
  - Changed in Phase 4c, **approved at the Checkpoint 4c review (2026-12-06)**: the **clipping rule**.
    - Now that capacity rows bind at baseline (the gateways; the 49.5-percentile sensitivity run), a closure can free room on such a row. Then trade unserved at baseline is shipped (net lost trade < 0), or trade is shipped more cheaply (rerouting < 0), and the raw index falls outside [−0.01, 1.01] for a real reason.
    - Such results are clipped to [0, 1] and flagged (column `index_clipped`) instead of stopping the program.
    - The index is empty when Δ social cost < 1 million USD, which now also covers scenarios that make the world better off (policy runs).
    - Details in `docs/model.md` §1.

### 4.4 Value curves
For each chokepoint: capacity from 100% to 0% in 10% steps → total cost. Plot all curves → `outputs/figures/value_curves.png`. The slope of each curve = shadow price; report where curves become steep.

### 4.5 Combined scenarios
(Hormuz + Bab-el-Mandeb), (Suez + Panama), (Malacca alone).

### 4.6 Country incidence
Allocate each pair's Δcost to exporter and importer countries in proportion to their BACI value within the pair; exporter/importer split from config (default 50/50, `ASSUMPTION`). Rank countries by Δcost / GDP → `outputs/tables/incidence.csv`. Show Central Asia separately.
- Changed by human decision after Checkpoint 4 (2026-12-05): Central Asia is **not reported for now**. Its results depend on a single Black Sea gateway. Alternative land gateways will be added in a separate phase, and Central Asia will be reported then.
- Added by human decision after Checkpoint 4b (2026-12-05):
  - **Armenia** is treated like Central Asia in Phase 4c: an inland node INL_ARM with gateways via Georgia's Black Sea ports and via Iran.
  - `incidence.csv` keeps the rows of the Central Asian countries and Armenia, with a column `provisional` = True until Phase 4c is done (`config.yaml → incidence.provisional`).
- Added by human decision after the Checkpoint 4b follow-ups (2026-12-06): after Phase 4c is approved, `provisional` is set to False and the column is kept.
  - Done after the Checkpoint 4c review (2026-12-06): `incidence.provisional` is empty, so the column is False for every country.
- Phase 4c reports Central Asia and Armenia separately (`outputs/tables/ca_incidence.csv`, Phase 4c below). Their rows in `incidence.csv` are the same numbers.

### 4.7 Extension (ask the human first) — Middle Corridor
Add a non-sea route CN_E/CN_N → BLACK/EU via Kazakhstan and the Caspian with capacity and cost per tonne from config (the human will provide sourced numbers). Measure how much it reduces costs under each closure.
- Note (Phase 4c): Phase 4c adds the Middle Corridor only for Central Asia's own trade. China–Europe transit through Kazakhstan, the route of this section, is not in the model.

### 4.8 Sensitivity
Vary shipping cost, holding rate, lost-trade factor and capacity percentile by ±50%. Does the chokepoint ranking change? Report Spearman rank correlations → `outputs/tables/sensitivity.csv`.
- Added by human decision after Checkpoint 3 (2026-12-05):
  - Every parameter without a source (`ASSUMPTION`) or taken from an unverified snapshot is varied too: shipping cost per class over the [low, high] range documented in `config.yaml`; `panama_eligible_share` per class (±50%, capped at 1); the dry-bulk refinement list (with / without); the electricity exclusion (with / without).
  - **Europe–US reassignment run:** reassign Europe ↔ US trade from US_W to US_E / US_G (in proportion to their weights) and report how the Panama results change (Panama tonnes, binding constraints and shadow prices, Panama closure value).
- Implementation (Phase 4): every run re-fits s and the Panama friction f and redoes the 7 closures. The Europe–US run is reported twice, with f re-fitted and with f fixed at the base value. The capacity percentile run uses 99 × 0.5 = 49.5 and 99 × 1.5 capped at 100 (`ASSUMPTION`). Spearman ρ compares each run's closure values with the base run's.
- Added by human decision after Checkpoint 4 (2026-12-05):
  - **Lost-trade factor:** 0.25, 0.75 and 1.0 (base 0.5). This replaces the lost-trade ×0.5 / ×1.5 runs; 0.25 and 0.75 are the same values.
  - **Pipeline tariff** (§3.8): ×0.5 / ×1.5.
  - Every run reports the classification of §4.3 (substitutable / non-substitutable) and the lost-trade share of each closure value. After Checkpoint 4b: the substitutability index and its class (index > 0.5), plus the class of the log rule as a robustness note.
- Added by human decision after the Checkpoint 4b follow-ups (2026-12-06): **every freight rate** (`shipping_cost_per_tonne_nm` of each class) is also run at ×0.5 and ×1.5 of its central value, in addition to the sourced [low, high] range. Every run also reports the `borderline` flag of each closure.
- Added in Phase 4b, listed at Checkpoint 4b for approval: **pipeline capacity ×0.5** (EIA capacity is not spare capacity, §3.8) and **no pipelines** (capacity 0, the Checkpoint 4 model).

### ✅ Checkpoint 4
All figures/tables saved; `outputs/results_summary.md` with the key numbers and 5 bullet-point findings (numbers only — no speculation).

### ✅ Checkpoint 4b (human decision after Checkpoint 4, 2026-12-05)
Re-run Phase 4 with the changes marked "after Checkpoint 4" (§3.2, §3.6, §3.8, §4.1–§4.3, §4.6, §4.8, §8). Same outputs, and the same `results_summary.md` rules.
- After Checkpoint 4b (human decision, 2026-12-05): apply the changes marked "after Checkpoint 4b" (§3.1, §3.2, §3.8, §4.2, §4.3, §4.6, §4.8, §8) and re-run Phase 4 before Phase 4c.
- After the Checkpoint 4b follow-ups (human decision, 2026-12-06): apply the changes marked "after the Checkpoint 4b follow-ups" (§3.1, §4.3, §4.8, §8) and re-run Phase 4 before Phase 4c. When Phase 4c is approved, set `provisional` = False and keep the column (§4.6).

## 6c. Phase 4c — Central Asia gateways (human decision, 2026-12-06)

The full specification is [`docs/central_asia_gateways.md`](docs/central_asia_gateways.md) (the human's text, verbatim), called "the gateways doc" below. Code: `src/gateways.py` (nodes, land legs, routes, capacities) and `src/central_asia.py` (scenarios, validation, sensitivity). Parameters: `config.yaml → central_asia`, with their status in `docs/parameters.md` §9.

Why: until Phase 4b every landlocked Central Asian country reached the sea only through the Black Sea region, so a Bosporus closure stranded all their overseas trade.

### 4c.1 Inland nodes (gateways doc §2.1)
- Each country gets one inland node: INL_KAZ, INL_UZB, INL_KGZ, INL_TJK, INL_TKM, plus **INL_ARM** for Armenia (§4.6).
- Their BACI trade with non-land partners becomes demand pairs (INL_c, d) and (d, INL_c), by class.
- Trade with China, Russia and neighbours stays excluded (§3.1, `land_pairs.central_asia`).
- Representative origins:
  - Kazakhstan has two. West (Atyrau) is used for liquid bulk; Centre (Karaganda) for dry bulk and general cargo.
  - The other countries use their capital.

### 4c.2 Gateway routes (gateways doc §2.2)
Route = land leg to the gateway's port + an existing sea route from that port's region to the destination.
- Imports use rail gateways in reverse. The oil pipelines (CPC, Atyrau–Samara, BTC) carry **crude oil only, exports only**.
- Each route carries the gateway label (G_RU_BLACK, G_RU_BALTIC, G_CPC, G_MC_POTI, G_MC_TURKEY, G_BTC, G_CN_LYG, G_IR_BND, G_GE_POTI) and its capacity row.

### 4c.3 Capacities (gateways doc §2.3, §3)
One LP row per gateway capacity group. Each row counts both directions and all countries and classes. Shadow prices are reported as for the chokepoints.

| Row | Capacity | Basis |
|---|---|---|
| gw_cpc | 72.5 Mt | sourced |
| gw_atyrau_samara | 17.43 Mt | 350,000 b/d |
| gw_btc | 2.2 Mt | sourced; policy 7 Mt |
| gw_titr (Middle Corridor to Poti and to Türkiye) | 4.5 Mt | policy 10 Mt |
| gw_ru_rail (Russian rail to Black Sea and Baltic ports) | 21.5 × 1.2 Mt | observed flow × headroom |
| gw_cn_lyg | 5.16 × 1.5 Mt | observed flow × headroom |
| gw_ir | (3.5 + 1.5) × 1.5 Mt | observed flow × headroom |

The gateway rows stay in place while the scale factor s is fitted (§3.4), as the pipeline rows do.

### 4c.4 Land cost (gateways doc §2.4)
- **Rail:** TITR rate per class × km + port handling.
- **Pipeline:** KazTransOil tariff, 4,963.25 KZT per tonne per 1,000 km, at 521.59 KZT/USD.
- **Distance:** TITR or CPC distances where they exist, otherwise great circle × 1.25.
- **Caspian:** the Caspian crossing is charged at 1 / 0.775.
- Added by human decision at the Checkpoint 4c review (2026-12-06): **holding cost on land legs.** The cargo's capital is tied up on the rail leg too: holding = value per tonne × `holding_rate_per_day` × (sailing days + land days).
  - Land days = the TITR transit time where the TITR tariff table gives one (Zhana-Karagandy → Batumi/Poti 17 days; Kulsary → Batumi/Poti 9 days; Zhana-Karagandy → Erzurum 9 days, plus Erzurum → Mersin at the average speed).
  - Otherwise km / average rail speed: 261.2 km/day = total km / total days of the TITR table (`ASSUMPTION`, `central_asia.rail_km_per_day`).
  - Pipelines (CPC, Atyrau–Samara, BTC): no holding cost (`ASSUMPTION`, as for the bypass pipelines of §3.8).

### 4c.5 Scenarios, validation, sensitivity (gateways doc §2.5, §2.6, §4)
Scenarios S1–S5, then S6.1–S6.5 (the same five with the policy capacities). All changes are measured against S1.
- Changed by human decision at the Checkpoint 4c review (2026-12-06):
  - **S5** = the observed 2026 caps, exactly as in validation B, stage 2 (Hormuz + Bab-el-Mandeb, 2026-07-20 to 2026-11-29): relative method and the ±20% rule, so the Bosporus is capped too. Plus the Russian rail restriction. The caps are computed from the S1 flows, also in the policy run.
  - **S5-full (Hormuz and Bab-el-Mandeb fully closed, Bosporus open)** = the full closure of Hormuz and Bab-el-Mandeb (capacity 0) plus the Russian rail restriction (the former S5). Called S5-worst until the Checkpoint 4d review, which renamed it because it is not the worst case for Central Asia (S5 also caps the Bosporus).
  - The policy runs are S6.1–S6.5 and S6.5-full.
  - **BTC as insurance:** Kazakhstan ships oil through BTC although it costs more than CPC, to diversify its export routes. The BTC shadow price under the Bosporus closure (S2) is reported as the value of that insurance.
  - **Scale factor:** acceptable; recorded as a limitation (§8). One more sensitivity run: s = 1 for every pair with an INL_ node (the other pairs keep s).

For each scenario, `src/central_asia.py` reports Central Asia's cost per country (USD and % of GDP) in four parts: rerouting, lost trade, saved shipping and net lost trade. It also reports flows per gateway, gateway shadow prices and the binding gateway of each country.

Other outputs:
- **Validation:** modeled gateway flows against the observed 2025 volumes.
- **Sensitivity:** headroom ×1.0 / 1.5 / 2.0; circuity 1.1 / 1.4; Atyrau–Samara ±30%; the upper pipeline tariff; the general-cargo rail rate from container prices; port handling at Ust-Luga only.

The tables are listed in `docs/data_dictionary.md`.

### 4c.6 Effect on the rest of the model
The gateways are part of the main model (`model.baseline`), so all Phase 3–4 results were re-run with them.

### 4c.7 Implementation choices not written in the gateways doc (listed at Checkpoint 4c for approval)
1. **Port handling:** 19.80 USD/t (Ust-Luga, the only sourced figure) at every rail gateway port, so that no gateway is favoured by a missing number. Sensitivity: Ust-Luga only.
2. **Sea leg:** starts at the region's representative port (e.g. Constanța for BLACK), not at the gateway port (e.g. Poti).
3. ~~No holding cost on land legs~~: changed at the Checkpoint 4c review (§4c.4).
4. **Pipeline links:** crude oil only, exports only.
5. **Places stood in for:** Kulsary for the West origin (TITR distance); Erzurum → Mersin by great circle × circuity; the PortWatch "Botas" terminal for Ceyhan; Aktau → Baku as the Caspian leg for every origin.
6. **Iran row:** gw_ir = (3.5 + 1.5) × 1.5, so the Uzbek 1.5 Mt is added before the headroom.
7. **Headroom sensitivity:** it also sets the Middle Corridor to its observed 4.12 Mt × headroom.
8. **Restriction (S3):** a dry-bulk-only row on the Russian rail links, with capacity = 3% of gw_ru_rail.
9. ~~S5 closes Hormuz and Bab-el-Mandeb completely~~: now S5-full (called S5-worst until the Checkpoint 4d review); S5 uses the observed 2026 caps (§4c.5).
10. **Inland-to-inland pairs** (e.g. KAZ ↔ UZB) are dropped: they never reach the sea.
11. **The Central Asia–China/Russia land rule** (§3.1).
12. **Binding gateway of a country:** the gateway row with the largest (tonnes × shadow price) on its pairs' cheapest routes at shadow prices.
13. **Container-price rail rate:** mid-price / 19.66 t per FEU / (great circle Xi'an → Baku × circuity).

The other items (and the clipping rule of §4.3, the Central Asia–China/Russia land rule of §3.1) were approved at the Checkpoint 4c review (2026-12-06).

### ✅ Checkpoint 4c
Stop and report (gateways doc §2.7): gateway flows (model vs observed), shadow prices per gateway per scenario, Central Asia incidence per scenario, and the binding gateway of each country. Also list everything done that this SPEC does not list, and the open questions.

### ✅ Checkpoint 4c review (human decision, 2026-12-06)
1. Index clipping with the `index_clipped` flag: approved (§4.3).
2. Central Asia–China and Central Asia–Russia trade stays land trade: approved (§3.1).
3. Lost-trade penalty for all pairs: revealed-preference floor (§3.2).
4. S5 = observed 2026 caps; the full closure is kept as S5-worst (§4c.5; renamed S5-full at the Checkpoint 4d review).
5. Scale factor: limitation (§8) + one sensitivity run with s = 1 for the INL_ nodes (§4c.5).
6. Holding cost on land legs (§4c.4). The other "done but not in SPEC" items of Checkpoint 4c are approved.
7. BTC: diversification; BTC shadow price under the Bosporus closure = value of the insurance (§4c.5).

Then re-run Phases 3–4c with these changes, set `provisional` = False (§4.6), and do Phase 4d.

---

## 6d. Phase 4d — Supplier switching for crude oil (human decision, 2026-12-06)

Why: with fixed bilateral demand (§8), an importer cannot replace Gulf oil with Atlantic or US oil when Hormuz closes. The human's view is that this is the main reason the model underestimates the rise at the Cape of Good Hope and misses the sign of the Southeast Asian straits in the 2026 validation. Code: `src/switching.py` ("Model S"); the model of Phases 3–4c is "Model F" (fixed demand). Parameters: `config.yaml → switching`.

### 4d.1 Scope
Crude oil only (HS 2709, demand column `crude`). Every other class keeps Model F.

### 4d.2 Supply, demand and flows
- Exporter regions i: supply S_i = baseline crude exports. Importer regions j: demand D_j = baseline crude imports. Same scaling (s) as now.
- Flows are allowed for **any** exporter–importer region pair, on the existing route sets (sea routes, bypass pipelines, Central Asian gateways).
- Each pair's flow is split into **b_ij ≤ B_ij** (the baseline bilateral volume, no premium) and **e_ij ≥ 0** (new or expanded relationships), which pays a **switching premium δ** per tonne.

### 4d.3 Switching premium δ
- δ = the 2024 average |Brent − Dubai| price spread, converted to USD per tonne. Source: World Bank Commodity Price Data (the Pink Sheet), monthly prices (`src/download_pinksheet.py`; cached in `data/raw/worldbank/`).
- Sensitivity: δ × 0 and δ × 2.
- **δ is set from the source, not tuned to the 2026 observations, so validation B stays out-of-sample.**

### 4d.4 Constraints
- Σ_j x_ij ≤ S_i: no spare capacity in the base case. Sensitivity: S_i × 1.05 (+5%, `ASSUMPTION`).
- Σ_i x_ij + u_j = D_j.
- All existing chokepoint, pipeline and gateway capacities.

### 4d.5 Checks and results
- **Check:** the baseline must reproduce the BACI bilateral crude pattern. Report the deviation.
- Re-run validations A and B with switching ("Model S") and compare with fixed demand ("Model F"). Do the Cape magnitude and the sign of the Southeast Asian straits improve?
- Re-run the closures (§4.3, §4.5) and report Model S vs Model F.

### 4d.6 Implementation choices not written above (listed at Checkpoint 4d for approval)
1. **Importer units:** in Model S the demand row of crude is one per importer region j (not per pair). Its lost-trade penalty is the tonne-weighted mean of the Model F penalties P[k] of j's baseline crude pairs.
2. **New pairs:** value per tonne (for the holding cost) = the exporter's tonne-weighted average crude value per tonne.
3. **Ship size at Panama:** per pair and proportional to the pair's flow: Panama routes of (i, j) ≤ panama share × all routes of (i, j). Model F's rule (≤ share × d_k) assumes fixed tonnes.
4. **s and Panama friction f:** Model S uses Model F's values (not re-fitted).
5. **δ counts as a real resource cost** (refinery adjustment), so it is part of the rerouting cost in the decomposition of §4.3.
6. **The Pink Sheet** is read with Python's standard library (an .xlsx file is a zip of XML files); no new package.
7. **δ** = mean over the 12 months of |Brent − Dubai|, not |annual mean Brent − annual mean Dubai| (the latter is reported for comparison).

### ✅ Checkpoint 4d
Stop and report: the baseline deviation from the BACI crude pattern; validations A and B, Model S vs Model F (Cape magnitude, sign of the Southeast Asian straits); closures, Model S vs Model F; the sensitivity runs. Begin with a short summary of what changed from the Checkpoint 4c review (items 1–7). Also list everything done that this SPEC does not list, and the open questions.

### ✅ Checkpoint 4d review (human decision, 2026-12-06)
1. **Baseline unserved: accepted.** The scaled run stays the main specification. It is reported as a result: Central Asian dry-bulk exports are gateway-capacity constrained at baseline (11.8 Mt unserved, of which Kazakh dry bulk 11.2 Mt), consistent with the 2026 reports of Russian rail bottlenecks. The result depends on the headroom assumption: with s = 1 for the INL_ nodes 2.39 Mt; with headroom ×2 0.02 Mt.
2. **Model S:** first (c), then (b) (§4d.7, §4d.8). Re-run validations A and B and the closures for Model S. **Model F stays the main model; Model S is a robustness check.**
3. **Southeast Asian straits:** recorded as a limitation (§8). The 2026 comparison is also reported against the Jan–Oct 2023 base. Two likely causes: re-sourcing of LNG and refined products (not modeled) and trade growth since 2019–23.
4. **Atyrau–Samara = 0 with s = 1:** documented (§8). BACI 2024 Kazakh crude (65.1 Mt) is below the 2025 level (75.3 Mt through the three pipelines) and below CPC's capacity (72.5 Mt), so CPC alone is enough.
5. **Borderline results:** reported as they are, with the `borderline` flag.
6. **S5-worst renamed** "S5-full (Hormuz and Bab-el-Mandeb fully closed, Bosporus open)", because it is not the worst case for Central Asia (§4c.5).

**After this the model is FROZEN: no new features or phases.** Then Phase 5 and Phase 6; stop at Checkpoint 5.

### 4d.7 Sanctions on Russian seaborne crude (Checkpoint 4d review, step c)
- Russia's crude exports get their own supply units ("BALTIC:RUS", "BLACK:RUS", "KR:RUS"). The countries that ban them get their own demand units ("<region>:ban"). Same tonnes as before: the units split each region's supply and demand by country.
- Banning countries: EU27, United Kingdom, United States, Canada (`config.yaml → switching.sanctions`).
- A banned unit pair has **no e-copy** (no new or expanded flow). Its b-copy (≤ the BACI 2024 tonnes) stays: BACI 2024 still records Russian crude to Hungary, Slovakia and the Czech Republic (Druzhba pipeline crude, exempt in the EU regulation) and small amounts to the Netherlands and Germany.
- Legal sources and start dates:
  - **EU:** Council Regulation (EU) 2022/879 of 3 June 2022 amending Regulation (EU) No 833/2014, OJ L 153, 3.6.2022, p. 53. Art. 3m(1): import ban on crude oil (CN 2709 00) originating in or exported from Russia. Art. 3m(3)(a): applies to crude from **5 December 2022**. Art. 3m(3)(d) and recital 16: crude delivered by pipeline is exempt. (page read)
  - **UK:** the import ban on Russian oil was inserted into SI 2019/855 by The Russia (Sanctions) (EU Exit) (Amendment) (No. 14) Regulations 2022, **SI 2022/850**. The Russia (Sanctions) (EU Exit) (Amendment) (No. 16) Regulations 2022, **SI 2022/1122**, made 1 November 2022, brought its start date forward to **5 December 2022** (regulation 3; reg. 46Z3 of SI 2019/855). (SI 2022/1122: page read; both **verified by the human**, Checkpoint 5 answers)
  - **US:** Executive Order 14066 of **8 March 2022**, Sec. 1(a)(i): ban on imports of Russian crude oil. Published in the Federal Register on 10 March 2022 at **87 FR 13625**. (page read on govinfo; **verified by the human**, Checkpoint 5 answers)
  - **Canada:** SOR/2022-52, registered and in force **10 March 2022**, s. 3.5(1) and Schedule 5, item 1 (HS 2709). Canada Gazette Part II, Vol. 156, No. 7, 30 March 2022. (page read)
  - **Japan** is not included: no legal ban, only a 2022 commitment to phase out Russian oil "in principle", with Sakhalin-2 crude exempt (search summary only).
- **Origin rule; Kazakh CPC crude is not banned** (Checkpoint 5 answers and follow-up): the ban follows the country of origin (BACI exporter = RUS). Kazakh crude shipped through the CPC pipeline and loaded at Novorossiysk is of Kazakh origin: its supply unit is INL_KAZ, never banned, for all four banning countries. Test: `test_sanctions_spare_kazakh_cpc_crude`. The legal treatment of CPC crude:
  - **US: not banned.** OFAC FAQ 1020, "Does Executive Order (E.O.) 14066 prohibit dealing in Kazakh-origin crude oil of the Caspian Pipeline Consortium ("CPC")?" Answer: "No." Released 8 March 2022, updated 18 March 2022, https://ofac.treasury.gov/faqs/1020 (page read).
  - **EU: not banned (verified by the human).** Art. 3m(3)(c) of Regulation 833/2014 (inserted by Regulation 2022/879) exempts seaborne crude that originates in a third country and is only loaded in, departing from or transiting through Russia, provided both its origin and its owner are non-Russian. The Commission FAQ on Art. 3m (as of 2 August 2023) names Kazakhstan as an example. The owner condition is not modeled: all Kazakh-origin crude counts as exempt.
  - **UK: uncertain** (sources as reported by the human). Reg. 46Z4 of SI 2019/855 bans oil "consigned from Russia", which on its face covers CPC loadings. Argus (22 May 2025) reported a UK proposal to exempt CPC Blend if its Russian content is at most 15%. UK General Licence INT/2026/9247168 (issued 19 March 2026, expires 18 March 2028) permits dealings with Transneft for Kazakh-origin crude that is only loaded in or transiting Russia, but it is issued under the financial-sanctions regulations, not the import ban. The volumes are small: about 24,000 b/d in early 2025 (Argus), about 1.2 Mt/yr at 7.33 bbl/t. Kazakh crude to the UK in BACI 2024: 0.39 Mt (0.50 Mt scaled), 0.6% of Kazakh crude exports. The model keeps the origin rule for the UK.
  - **Canada:** not checked; Kazakh crude to Canada in BACI 2024 is 0 t.

### 4d.8 Calibrated pair-specific cost terms (Checkpoint 4d review, step b)
- A term t_ij (USD per tonne, either sign) is added to every route of unit pair (i, j), on both the b-copy and the e-copy. δ still applies only to e (new or expanded flows).
- The terms are the **smallest adjustments** (minimum Σ|t_ij|) that make the BACI 2024 crude pattern optimal in Model S at baseline: inverse optimization on the LP optimality conditions (complementary slackness), with the other classes and the capacity shadow prices fixed at the Model F baseline solution. Details in `docs/model.md` §3.
- A margin ε = 0.01 USD/t (`ASSUMPTION`, tie-break) makes every unused option cost at least ε more, so the BACI pattern is the only optimal pattern.
- The terms are fitted at baseline only (2024 data) and kept fixed in the scenarios, so validation B stays out-of-sample. In the sensitivity runs (δ × 0, δ × 2, supply +5%) they are re-fitted.

### 4d.9 Implementation choices not written above (listed at Checkpoint 5 for approval)
1. **Japan excluded** from the banning countries (no legal ban; §4d.7).
2. **Margin** ε = 0.01 USD/t (§4d.8).
3. **t counts as a real cost** (like δ), so it is part of the rerouting cost. The baseline total cost of Model S is therefore higher than Model F's (323.26 bn vs 320.35 bn).
4. **Terms on new pairs** (no BACI tonnes) are allowed: they only need to be large enough that the new pair is not cheaper than the observed pattern.
5. **Unweighted L1:** every unit pair has the same weight in Σ|t|, whatever its tonnes.
6. **Effective cost of a pair** = its cheapest route with the Model F baseline shadow prices added (and Panama's share rule). Model S without the terms (with sanctions) is also reported, as "S0".

---

## 7. Phase 5 — Streamlit app

- Loads only precomputed files from `data/processed/` (no live downloads).
- Sidebar: capacity slider 0–100% per chokepoint; presets "Baseline", "Red Sea 2024", "Hormuz 2026", "Hormuz + Bab-el-Mandeb 2026"; sliders for key parameters.
- Main: pydeck map (regions, chokepoints coloured by utilization, top rerouted flows); KPIs (Δ total cost, unserved tonnes/value); table of 15 most affected countries; table of shadow prices.
- LP must solve in < 3 seconds.
- Footer: data sources and citations (PortWatch, CEPII BACI, searoute) and a one-line limitations note.
- README: how to deploy on Streamlit Community Cloud.

### 7.1 Implementation choices not written above (listed at Checkpoint 5 for approval)
1. **Calibration file:** besides `data/processed/`, the app reads `config.yaml`, `regions.yaml` and s, f from `outputs/tables/calibration.csv` (re-fitting them would take minutes).
2. **Parameter sliders:** shipping cost per tonne-mile (×0.5–1.5) and the lost-trade factor (0.25–1.0); s and f stay at their calibrated values.
3. **Presets** = the caps of validations A and B (relative method, ±20% rule), rounded to 0.01% of capacity. The preset can also be chosen in the link (`?preset=Hormuz+2026`).
4. **Map:** straight arcs between the region ports of the 15 pairs with the most rerouted tonnes (rerouted = half the sum of |Δx| over the pair's routes, minus the change in unserved tonnes), not the sea routes themselves. Chokepoints: the mean position of their PortWatch points.
5. **Countries:** cost as % of GDP, as in §4.6. **Shadow prices:** the seven chokepoints always; pipelines and gateways only when they bind.
6. **Theme:** `.streamlit/config.toml` (light theme, the blue of the figures' ramp, viewer toolbar).

### ✅ Checkpoint 5
App runs locally; screenshot saved to `outputs/figures/app.png`.

---

## 8. Phase 6 — Reproducibility and paper assets

- `run_all.py` reproduces everything from `data/raw/`.
- `README.md`: question, method, data, how to run, limitations.
- `docs/model.md`: full mathematical formulation in LaTeX, notation table, explanation of duality and value curves.
- Limitations to list: aggregation to regions; fixed demand (no trade or price response); linear costs; no port congestion/queueing; route avoidance modeled as capacity caps; AIS data uncertainty; BACI tonnage imputation.
  - Added by human decision at Checkpoint 2 (2026-12-05):
    - **Panama and ship size:** the largest ships (Capesize bulk carriers, VLCC tankers, ultra-large container vessels) cannot use the Panama Canal. The model has one fleet, so it can send any cargo through Panama, including cargo that in reality moves on these ships. (After Checkpoint 3 the commodity classes of §3.6 limit this, but the eligible shares are `ASSUMPTION`.)
    - **Australia at Sydney:** all of Australia's trade is assigned to region OCE (port: Sydney), but most of its bulk exports (iron ore, LNG) leave from north-west Australia (Port Hedland, Dampier). Sea distances for Australian trade are therefore off (e.g. Sydney → Shanghai is longer than Port Hedland → Shanghai).
  - Added by human decision after the demand summary (Phase 3, 2026-12-05):
    - **Russia → China by sea:** the land-border rule drops all RUS→CHN trade (287 Mt in BACI 2024), but part of it is seaborne (e.g. crude oil from western Russian ports to China via Suez and Malacca). Those tonnes are missing from the model's chokepoint flows.
  - Added by human decision after Checkpoint 3 (2026-12-05):
    - **Europe ↔ US West Coast:** the US split weights are the same for every trading partner, so part of Europe–US trade starts or ends on the US West Coast and must cross Panama (80 Mt at baseline, 17% of modeled Panama tonnes). In reality most of this trade uses Atlantic and Gulf ports. Sensitivity run in 4.8.
    - **Cape Horn / Magellan:** searoute's `chili` passage stands for both the Magellan Strait and Cape Horn / Drake Passage, while PortWatch only counts the Magellan Strait. Modeled and observed tonnes are not comparable; reporting only, labelled "Cape Horn / Magellan (searoute chili)".
  - Added by human decision after Checkpoint 4 (2026-12-05):
    - **Air cargo:** HS 71 is dropped because it travels by air (§3.6). Other high-value goods also travel by air (e.g. pharmaceuticals, electronics) but stay in the model as sea cargo. Their high value per tonne raises the holding cost and the lost-trade penalty.
    - **Southeast Asia routing:** when traffic avoids Suez and goes around the Cape, searoute sends Asia–Europe ships through Sunda (or Lombok) instead of Malacca. The model therefore moves tonnes between the individual straits that in reality mostly stay in Malacca. This is why the Southeast Asian straits are compared combined (§4.1).
    - **Bypass pipelines** (§3.8): (i) EIA capacities are total, not spare; part is already used by exports that the baseline ships from REDSEA and OMAN; (ii) pipelines link regions, so any liquid bulk of region GULF can use them (in reality only some exporters' crude oil reaches them; the class `liquid_bulk` also includes LNG and LPG); (iii) the tariff is an `ASSUMPTION`. After Checkpoint 4b, only crude oil (HS 2709) may use them, but still the crude of any GULF exporter.
  - Added by human decision after Checkpoint 4b (2026-12-05):
    - **Fixed bilateral demand (no supplier switching):** each exporter–importer pair keeps its tonnes, so an importer cannot replace Gulf oil with Atlantic or US oil when Hormuz is closed. The human's view is that this is the main reason the model underestimates the rise at the Cape of Good Hope and misses the Southeast Asian straits in the 2026 validation. Phase 4d (Model S) addresses it for crude oil only; every other class keeps fixed bilateral demand.
    - **Continental Europe as land trade** (§3.1): part of this trade is seaborne in reality, e.g. Norwegian exports to Poland across the Baltic. After the Checkpoint 4b follow-ups (2026-12-06), Ukraine is no longer in the list; Norway → Poland turned out to be mostly crude oil (78% of tonnes, BACI 2024), which goes by tanker.
  - Added by human decision before Phase 4c (2026-12-06):
    - **Bosporus fit:** demand is BACI 2024, but the observed reference is the 2019–23 mean, which includes years when Ukraine's sea exports were disrupted. The baseline fit table therefore also compares the Bosporus with its observed 2024 tonnes (§Checkpoint 3).
      - Before Phase 4c the model sent 529.7 Mt through the Bosporus: 1.21 × the 2019–23 mean of 436.5 Mt.
      - With the Central Asian gateways and the Central Asia–China/Russia land rule it sends 459.2 Mt: 1.05 × the 2019–23 mean and 1.06 × the 2024 level (433.4 Mt).
      - After the Checkpoint 4c review (penalty floor, holding cost on land legs) it sends 456.8 Mt: 1.05 × both.
  - Phase 4c (gateways doc §4, to record):
    - Gateway capacities other than CPC and BTC are **observed flows plus headroom**, not engineering capacities (sensitivity: headroom ×1.0, ×1.5, ×2.0).
    - TITR tariffs exclude rolling stock and port charges. Russian, Chinese and Iranian rail tariffs are approximated with the TITR per-t-km rates.
    - **Representative origin points** simplify each country's geography.
    - **Demand stays fixed:** Central Asian exporters cannot switch buyers (for example, sell oil to China instead of Europe).
    - The 2026 gateway restrictions come from **news reports**, not official statistics.
  - Phase 4c, added by the coding agent (listed at Checkpoint 4c):
    - **Sea leg:** starts at the port region's representative port, not at the gateway port (e.g. Constanța, not Poti).
    - **Scale factor:** s scales Central Asian demand too. Kazakh crude in the model is 82.1 Mt, against 75.3 Mt observed through the three pipelines in 2025 (65.1 Mt before scaling). Accepted as a limitation at the Checkpoint 4c review (2026-12-06); sensitivity run with s = 1 for the INL_ nodes (§4c.5).
    - **Transit cargo:** the observed Middle Corridor and Lianyungang volumes include transit cargo of other countries (e.g. China), which the model does not carry.
    - **Russian rail:** the model's Russian rail gateways reach only Russian seaports (Black Sea, Baltic). Observed Kazakh rail exports through Russia also go to third countries over land.
  - Checkpoint 4d review (human decision, 2026-12-06):
    - **Southeast Asian straits:** in validation B the model gives a fall in tonnes (−14.4% in stage 1, −16.7% in stage 2) where PortWatch observes a rise: +20.4% and +19.1% against the 2019–23 mean, still +3.8% and +2.6% against Jan–Oct 2023. Model S (supplier switching for crude) does not fix the sign. Two likely causes: (i) re-sourcing of LNG and refined products after the Gulf closures (not modeled: only crude oil can switch suppliers); (ii) trade growth since 2019–23 (demand is BACI 2024 and the reference the 2019–23 mean).
    - **Baseline unserved trade:** at baseline 11.8 Mt cannot be served, almost all Kazakh dry bulk (11.2 of 23.3 Mt). Reported as a result (Central Asian dry-bulk exports are gateway-capacity constrained, consistent with the 2026 reports of Russian rail bottlenecks), but it depends on the headroom assumption: 2.39 Mt with s = 1 for the INL_ nodes, 0.02 Mt with headroom ×2, 21.6 Mt with headroom ×1.0.
    - **Atyrau–Samara = 0 with s = 1:** BACI 2024 Kazakh crude (65.1 Mt) is below CPC's capacity (72.5 Mt) and below the 2025 observed total of the three pipelines (75.3 Mt), so without the scale factor CPC alone carries it.
    - **Model S calibration:** (i) the terms make the 2024 pattern optimal but not unique when δ = 0 (b and e then cost the same; the δ × 0 run moves 1,411 Mt at baseline); (ii) the largest terms sit on tiny pairs with unusual values per tonne (e.g. −300 USD/t on a pair with almost no tonnes); (iii) the minimum-Σ|t| solution is not unique; (iv) Japan is not a banning country; (v) the terms are fitted with the Model F baseline shadow prices. Details in the Checkpoint 5 answers below.
    - **Borderline results** are reported as they are, with the `borderline` flag.
  - Found by the coding agent at the Checkpoint 4d review (listed at Checkpoint 5):
    - **Druzhba pipeline crude goes by sea in the model:** Russian crude to Hungary, Slovakia and the Czech Republic (11.5 Mt in BACI 2024, before scaling) is not land trade under the rules of §3.1 (no shared border, Russia not in continental Europe), so the model ships it by sea, in Model F and Model S alike.

### 8.1 Implementation choices not written above (listed at Checkpoint 5 for approval)
1. **`run_all.py --quick`:** skips the SPEC §4.8 sensitivity analysis and the Central Asian sensitivity runs (about 15 minutes instead of 35). Without the flag everything runs.
2. **Final figures and tables** (`src/paper_assets.py`, which only reads the tables of Phases 4–4d): `closure_decomposition.png`, `incidence_top.png`, `model_s_validation.png`, `central_asia.png`; `final_closures.csv` (Model F with Model S next to it) and `final_validation.csv`.
3. **README** reorganised as question, main results, method (overview and detail), data, how to run, limitations; the general limitations of §8 come first.

### ✅ Checkpoint 5 answers (human decision, 2026-12-06)
1. **Terms on tiny pairs:** keep them, as a documented caveat. The largest terms (−300 to −41 USD/t) sit on 10 pairs with less than 100 t each, together less than 0.001 Mt. Reported with the tonne-weighted statistics: mean |t| 2.55 USD/t on baseline pairs; 20.2% of baseline tonnes with |t| > 5; at most 18.71 USD/t on the 185 pairs with at least 1 Mt.
2. **Model S in validation A (Red Sea 2024):** reported as it is (2 of 3 signs right, mean absolute error 24.5 pp, against 3 of 3 and 23.1 pp for Model F). Model S targets crude re-sourcing, which mattered in 2026, not in 2024.
3. **δ × 0:** reported as it is. With δ = 0 the LP has multiple optimal solutions (degeneracy): the b-copy and the e-copy of a pair cost the same, so the 2024 pattern is optimal but not unique, and the solver returns another optimum (1,411 Mt changes supplier at baseline).
4. **Druzhba pipeline crude** (Hungary, Slovakia, Czech Republic, shipped by sea in the model): a limitation only (§8).
- **Legal sources verified by the human** (§4d.7): UK SI 2022/850 (inserted the ban) and SI 2022/1122 (start date brought forward to 5 December 2022); US Executive Order 14066 of 8 March 2022, 87 FR 13625 (10 March 2022).
- **Kazakh CPC crude:** checked that the ban does not apply to it (origin rule, OFAC FAQ 1020; §4d.7). Test added: `test_sanctions_spare_kazakh_cpc_crude` in `tests/test_model.py`.
- **The model stays frozen;** no other changes.

### ✅ Checkpoint 5 follow-up (human decision, 2026-12-06)
Docs only, no model change. Treatment of Kazakh CPC crude (§4d.7):
- **EU:** confirmed not banned: Art. 3m(3)(c) of Regulation 833/2014 (third-country origin and non-Russian owner, only loaded in or transiting Russia); the Commission FAQ on Art. 3m (as of 2 August 2023) names Kazakhstan. Verified by the human.
- **UK:** uncertain. Reg. 46Z4 bans oil "consigned from Russia"; a 2025 proposal to exempt CPC Blend (Argus, 22 May 2025); General Licence INT/2026/9247168 is under the financial-sanctions regulations, not the import ban. Volumes small: about 24,000 b/d in early 2025 (Argus). The model keeps the origin rule.
