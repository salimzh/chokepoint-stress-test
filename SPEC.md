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
- Changed by human decision after Checkpoint 3 (2026-12-05): `shipping_cost_per_tonne_nm` is set per commodity class (§3.6) from public freight-rate data; `toll_per_tonne` = official toll revenue / official cargo tonnage of each canal (Suez 6.79, Panama 11.53 USD/t). Every value has its source in `config.yaml`; values without a source stay `ASSUMPTION` and enter the 4.8 sensitivity analysis. Modeled toll revenue is compared with the official Suez and Panama revenue.
  - Corrected in Phase 4: the Checkpoint 3 values (5.67 and 6.45) divided by the canals' ship-size tonnages (Suez net tonnage, Panama PC/UMS) instead of cargo tonnes.
  - Added by human decision after Checkpoint 3: the toll revenue comparison is a **sanity check only**. It is not a calibration target. Report next to it the gap between the canal authorities' cargo tonnage and PortWatch tonnage (the two data sources do not agree).
  - Every parameter, the exact number found, its source, its date and whether it was read on the page or only in a search summary: `docs/parameters.md`.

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

### ✅ Checkpoint 3 — print/plot:
- Baseline total cost (USD), total unserved tonnes.
- Modeled vs observed annual tonnes per chokepoint (table + scatter, correlation) → `outputs/figures/baseline_fit.png`.
- Which capacity constraints bind; shadow prices.
- Solve time.

---

## 6. Phase 4 — Validation and scenarios

### 4.1 Validation A — Red Sea crisis
Set Bab-el-Mandeb capacity to its **observed 2024 average** (PortWatch). Compare predicted % change in annual tonnes at Suez, Bab-el-Mandeb and Cape of Good Hope (`south_africa`) vs observed % change (2024 vs pre-crisis baseline). Output table + bar chart "model vs reality" → `outputs/figures/validation_redsea.png`.
- Added by human decision after Checkpoint 3 (2026-12-05): Panama capacity is also set to its observed 2024 level (the 2023–24 Panama drought), and Panama is compared too.

### 4.2 Validation B — 2026 disruptions
Hormuz capacity at observed level after 2026-03-02; then add Bab-el-Mandeb at observed level after 2026-07-20. Compare predicted vs observed changes; report unserved tonnes and value. → `outputs/figures/validation_2026.png`.

### 4.3 Closure value
For each capacitated chokepoint: capacity = 0 → Δ total cost (USD), unserved tonnes and value. Ranked table → `outputs/tables/closure_value.csv`.

### 4.4 Value curves
For each chokepoint: capacity from 100% to 0% in 10% steps → total cost. Plot all curves → `outputs/figures/value_curves.png`. The slope of each curve = shadow price; report where curves become steep.

### 4.5 Combined scenarios
(Hormuz + Bab-el-Mandeb), (Suez + Panama), (Malacca alone).

### 4.6 Country incidence
Allocate each pair's Δcost to exporter and importer countries in proportion to their BACI value within the pair; exporter/importer split from config (default 50/50, `ASSUMPTION`). Rank countries by Δcost / GDP → `outputs/tables/incidence.csv`. Show Central Asia separately.

### 4.7 Extension (ask the human first) — Middle Corridor
Add a non-sea route CN_E/CN_N → BLACK/EU via Kazakhstan and the Caspian with capacity and cost per tonne from config (the human will provide sourced numbers). Measure how much it reduces costs under each closure.

### 4.8 Sensitivity
Vary shipping cost, holding rate, lost-trade factor and capacity percentile by ±50%. Does the chokepoint ranking change? Report Spearman rank correlations → `outputs/tables/sensitivity.csv`.
- Added by human decision after Checkpoint 3 (2026-12-05):
  - Every parameter without a source (`ASSUMPTION`) or taken from an unverified snapshot is varied too: shipping cost per class over the [low, high] range documented in `config.yaml`; `panama_eligible_share` per class (±50%, capped at 1); the dry-bulk refinement list (with / without); the electricity exclusion (with / without).
  - **Europe–US reassignment run:** reassign Europe ↔ US trade from US_W to US_E / US_G (in proportion to their weights) and report how the Panama results change (Panama tonnes, binding constraints and shadow prices, Panama closure value).
- Implementation (Phase 4): every run re-fits s and the Panama friction f and redoes the 7 closures. The Europe–US run is reported twice, with f re-fitted and with f fixed at the base value. The capacity percentile run uses 99 × 0.5 = 49.5 and 99 × 1.5 capped at 100 (`ASSUMPTION`). Spearman ρ compares each run's closure values with the base run's.

### ✅ Checkpoint 4
All figures/tables saved; `outputs/results_summary.md` with the key numbers and 5 bullet-point findings (numbers only — no speculation).

---

## 7. Phase 5 — Streamlit app

- Loads only precomputed files from `data/processed/` (no live downloads).
- Sidebar: capacity slider 0–100% per chokepoint; presets "Baseline", "Red Sea 2024", "Hormuz 2026", "Hormuz + Bab-el-Mandeb 2026"; sliders for key parameters.
- Main: pydeck map (regions, chokepoints coloured by utilization, top rerouted flows); KPIs (Δ total cost, unserved tonnes/value); table of 15 most affected countries; table of shadow prices.
- LP must solve in < 3 seconds.
- Footer: data sources and citations (PortWatch, CEPII BACI, searoute) and a one-line limitations note.
- README: how to deploy on Streamlit Community Cloud.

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
