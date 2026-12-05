# chokepoint-stress-test
Open LP model and interactive stress test of global maritime chokepoints (IMF PortWatch + CEPII BACI)

See [SPEC.md](SPEC.md) for the full project specification.

## Setup

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

[requirements.txt](requirements.txt) pins the exact package versions used (Python 3.12).

## Phase 1 — data download

Run from the project folder. Raw downloads are cached in `data/raw/` and are never downloaded twice.

```bash
python src/download_portwatch.py   # IMF PortWatch chokepoints, ports, 2024 port volumes -> data/processed/
python src/download_baci.py        # CEPII BACI trade (HS22, release V202601, year 2024) -> data/raw/baci/
python src/download_gdp.py         # World Bank GDP (+ Taiwan from IMF WEO) -> data/processed/gdp.csv
```

**PortWatch data as of 2026-11-29.** The project uses one frozen PortWatch snapshot (downloaded 2026-12-05, last day 2026-11-29; `portwatch.data_as_of` in [config.yaml](config.yaml)). It is not re-downloaded.

GDP is each country's latest available World Bank value; its year is in `gdp_year`, and values older than 2023 are flagged `stale`. Taiwan, which the World Bank does not cover, uses the IMF World Economic Outlook (column `source`).

Field names and units: [docs/data_dictionary.md](docs/data_dictionary.md).

## Phase 2 — regions and candidate routes

```bash
python src/regions.py               # country -> region mapping -> data/processed/country_to_region.csv
python src/routes.py --checks-only  # route sanity checks only (SPEC §2.1)
python src/routes.py                # checks, all candidate routes -> data/processed/routes.csv, map -> outputs/figures/route_check.png
```

Regions and country assignments: [regions.yaml](regions.yaml). Countries with several coasts (`country_splits` in [config.yaml](config.yaml)) are split over regions in proportion to their 2024 port tonnes from IMF PortWatch: export tonnes for their exports, import tonnes for their imports. Each port goes to the region closest by sea ([data/processed/split_ports.csv](data/processed/split_ports.csv)).

## Phase 3 — demand and the LP model

```bash
python src/download_gravity.py   # CEPII Gravity land borders -> data/processed/contig_pairs.csv
python src/demand.py             # BACI -> region-pair demand -> data/processed/demand.csv
python src/pipelines.py          # bypass pipeline routes -> data/processed/pipeline_routes.csv (for inspection)
python src/model.py              # baseline LP: costs, capacities, scale factor, duals, fit
python -m pytest tests -v        # LP tests (SPEC §3.5 to §3.8)
```

Demand is split into three commodity classes by HS code (SPEC §3.6): liquid bulk (HS 27: crude oil, petroleum products, LNG), dry bulk (ores, minerals, coal, grain, oilseeds, fertilizers and a few other bulk products) and general cargo (everything else). Each class has its own shipping cost per tonne-mile, its own value per tonne, and a share of tonnes that fits the Neopanamax locks: only that share of each pair's trade may use the Panama Canal. Results are reported by class, and split into energy and non-energy: energy is all of HS 27 except electricity, coal and petroleum coke included, whatever their class.

Before the imputation of missing quantities, a few BACI flows with impossible tonnages are fixed: a flow of at least 1 Mt priced below 0.2 × the median price of its HS6 product gets tonnes = value / median price (`quantity_cleaning` in config.yaml). One example is UAE → Thailand crude oil, reported as 151.7 Mt at 97 USD/t. Electricity (HS 2716) moves by cable and is dropped. Precious stones, precious metals and jewellery (HS 71) travel by air and are dropped too: 0.58 Mt, but 0.735 trillion USD.

Trade between neighbours (shared land border), inside the EU and inside the Eurasian Economic Union is dropped as mostly land/pipeline trade (`land_pairs` in config.yaml), except India–China and China–Pakistan, which trade port to port. Trade inside **continental Europe** is dropped too (`ASSUMPTION`): both countries among the EU members, Moldova, Belarus, the Western Balkans (Albania, Bosnia and Herzegovina, Montenegro, North Macedonia, Serbia; BACI has no Kosovo code), and Switzerland. Ukraine and Norway are not in this list. Ukraine's trade with non-neighbouring EU countries goes mainly by sea through the Black Sea and the Bosporus (trade with its neighbours is already dropped by the land-border rule). Norway → Poland is mostly crude oil (78% of its 13.4 Mt in BACI 2024), which goes by tanker. Since Phase 4c, trade of the five Central Asian countries with China or Russia is dropped too (land and pipeline trade, e.g. Turkmen gas to China). Tolls are treated as transfers: every solution reports shipper cost (with tolls), real resource cost (without tolls) and toll revenue for Egypt (Suez) and Panama. Outputs: [outputs/tables/baseline_fit.csv](outputs/tables/baseline_fit.csv), [outputs/tables/baseline_flows_by_class.csv](outputs/tables/baseline_flows_by_class.csv), [outputs/tables/baseline_costs_by_class.csv](outputs/tables/baseline_costs_by_class.csv), [outputs/figures/baseline_fit.png](outputs/figures/baseline_fit.png).

Model chokepoints are compared with PortWatch (2019-01 to 2023-10 mean). The Bosporus is also compared with its observed 2024 tonnes, because demand is BACI 2024 while the 2019–23 mean includes years when Ukraine's sea exports were disrupted: modeled 459.2 Mt vs 436.5 Mt (2019–23 mean, ratio 1.05) and 433.4 Mt (2024, ratio 1.06). searoute's `sunda` is compared with Sunda + Lombok combined. Malacca + Sunda + Lombok together are reported as the **Southeast Asian straits**; this group is the main comparison, the single straits come second (see Limitations). `chili` is labelled "Cape Horn / Magellan (searoute chili)" and is reporting only.

**Bypass pipelines** (SPEC §3.8, crude oil only, HS 2709). Oil can avoid Hormuz through the Saudi East-West pipeline (Gulf → Yanbu on the Red Sea) and the UAE Abu Dhabi pipeline (Gulf → Fujairah), together 4.7 million barrels per day, and through Iran's Goreh–Jask pipeline (0.3 million b/d). It can avoid Suez through SUMED (Red Sea → Mediterranean, 2.5 million b/d). Source: US EIA, *World Oil Transit Chokepoints*. Barrels become tonnes with 7.33 barrels per tonne (OPEC). A pipeline route is a sea leg, then the pipeline, then a sea leg; it never crosses the chokepoint the pipeline avoids. Each pipeline used adds a tariff of 5 USD/t (`ASSUMPTION`). The model uses the total EIA capacity and keeps the pipelines open at baseline, because Saudi exports from the Red Sea and UAE exports from Fujairah are real. Use and spare capacity at baseline ([outputs/tables/baseline_pipelines.csv](outputs/tables/baseline_pipelines.csv)): East-West + Abu Dhabi 96.0 of 234.0 Mt/yr used (138.0 spare), Goreh–Jask 0 of 14.9 Mt/yr, SUMED 119.7 of 124.5 Mt/yr (4.8 spare). For comparison, BACI records 90.2 Mt of Saudi crude exports from the Red Sea region and 32.7 Mt of UAE crude exports from the Gulf of Oman region (before scaling).

Cost parameters and their sources are in [config.yaml](config.yaml) (`costs`). [docs/parameters.md](docs/parameters.md) lists, for every parameter, the exact number found, its source, its date and whether it was read on the page or only in a search summary. Each canal's toll per tonne is its official toll revenue divided by its official cargo tonnage: Suez 6.79 USD/t (2022) and Panama 11.53 USD/t (FY2023). The shipping costs per tonne-mile are ranges built from 2023 freight-rate snapshots (single days; no free annual averages exist). The Panama-eligible shares have no public source. Both are `ASSUMPTION` and are varied in the sensitivity analysis (SPEC §4.8).

**Calibration (in-sample) and validation (out-of-sample).** Two numbers are fitted to data, both on the pre-crisis baseline (2019-01 to 2023-10) only ([outputs/tables/calibration.csv](outputs/tables/calibration.csv)):

- **Scale factor s = 1.262.** It multiplies all demand so that modeled tonnes through Malacca + Suez + Panama equal PortWatch (3,858 Mt per year). The pipeline and Central Asian gateway capacities do not grow with demand, so s is found by repeating s ← s × observed / modeled until it stops changing.
- **Panama friction f = 2.88 USD per tonne.** It is added to every route through Panama and stands for waiting, slot reservation and draft costs. It is chosen so that the modeled baseline Panama flow (323.2 Mt) matches PortWatch (321.7 Mt).

No other chokepoint is calibrated. The 2024 Red Sea / Panama drought and the 2026 Hormuz / Bab-el-Mandeb disruptions are not used to choose any number, so the Phase 4 validations are out-of-sample tests.

The modeled toll revenue is compared with the canals' official revenue as a **sanity check only**: Suez 8.62 bn USD modeled vs 8.00 bn official (ratio 1.08), Panama 3.73 vs 3.35 bn (1.11). The canal authorities' cargo tonnage and PortWatch disagree: Suez 1,177 Mt (2022) vs PortWatch 1,001 Mt; Panama 290 Mt (FY2023) vs 322 Mt.

## Phase 4 — validation and scenarios

```bash
python src/scenarios.py      # validations A and B, closures, value curves, combined scenarios, incidence
python src/sensitivity.py    # SPEC §4.8: closure ranking under changed parameters (about 28 minutes)
```

Every scenario starts from the calibrated baseline and changes only chokepoint capacities.

- **Validation A** (2024): Bab-el-Mandeb and Panama (drought) are capped at their observed 2024 change.
- **Validation B** (2026): stage 1 caps Hormuz and Bab-el-Mandeb at their observed change from 2026-03-02 to 2026-07-19, stage 2 from 2026-07-20 to the last PortWatch day.
- **Which chokepoints are capped.** In each validation window, every chokepoint whose observed change (against 2019-01 to 2023-10) is beyond ±20% is also capped, except the ones being compared: Suez, the Cape of Good Hope and the Southeast Asian straits (`scenarios.auto_cap` in config.yaml). This adds the Bosporus (−48.4%) to stage 2 of validation B; it adds nothing to validation A or stage 1.
- **How a cap is set.** Main method (*relative cap*): the model's own baseline flow × (1 + observed % change since 2019-01 to 2023-10). Robustness check (*absolute cap*): the observed tonnes in the window. Both are reported.
- **Two reference periods.** Observed changes are shown against the 2019-01 to 2023-10 mean and against Jan–Oct 2023 (the last months before the crisis), to separate trade growth from rerouting.
- **Closure value:** each capacitated chokepoint is closed one at a time. Each closure cost is split into **rerouting cost** (extra real cost of the trade still shipped), **value of lost trade** (penalty × tonnes no longer shipped) and **saved shipping** (the shipping cost of that lost trade, no longer paid). Net lost trade = value of lost trade − saved shipping, so rerouting + net lost trade = the social cost change. The **substitutability index** is the lost-trade share, net lost trade / social cost change, from 0% (all the cost is rerouting) to 100% (all the cost is lost trade). It is reported for every scenario. A chokepoint is **non-substitutable** when the index is above 50%, and **substitutable** otherwise. A result whose index is within 5 percentage points of 50% (45% to 55%) is flagged **borderline** in every table, because a small change in the inputs could flip its class. The formulas are in [docs/model.md](docs/model.md). (The older rule, comparing the cost per tonne with the rerouting premium and the penalty on a log scale, is kept only as a robustness note; it agrees with the new rule in every main scenario and differs in 1 of the 252 sensitivity closures. Since Phase 4c, an index outside [0, 1] is clipped and flagged `index_clipped`: a closure can free room on a row that binds at baseline, so a part can be negative; this happens in 1 of the 252 sensitivity closures.)
- **Value curves:** capacity goes from 100% to 0% in 10% steps.
- **Combined scenarios:** Hormuz + Bab-el-Mandeb; Suez + Panama; Malacca alone.
- **Country incidence:** each pair's cost change is shared 50/50 between exporters and importers, by BACI value. Lost toll revenue goes to Egypt and Panama. Kazakhstan, Kyrgyzstan, Tajikistan, Turkmenistan, Uzbekistan and Armenia are in [incidence.csv](outputs/tables/incidence.csv) with `provisional` = True until Checkpoint 4c is approved. Since Phase 4c they reach the sea through their land gateways (below), no longer only through the Black Sea.

Tables are in [outputs/tables/](outputs/tables/) (described in [docs/data_dictionary.md](docs/data_dictionary.md) §5). The sensitivity analysis also varies each class's freight rate over its sourced range and at ×0.5 / ×1.5 of its central value, the lost-trade factor (0.25, 0.75, 1.0; base 0.5), the pipeline tariff (×0.5, ×1.5), the pipeline capacity (×0.5) and a run without pipelines. Figures: [validation_redsea.png](outputs/figures/validation_redsea.png), [validation_2026.png](outputs/figures/validation_2026.png), [value_curves.png](outputs/figures/value_curves.png). Key numbers: [outputs/results_summary.md](outputs/results_summary.md).

## Phase 4c — Central Asian gateways

```bash
python src/gateways.py        # land legs and gateway routes -> data/processed/gateway_*.csv (for inspection)
python src/central_asia.py    # scenarios, validation, sensitivity (add --quick to skip the sensitivity)
```

Specification: [docs/central_asia_gateways.md](docs/central_asia_gateways.md). Kazakhstan, Uzbekistan, Kyrgyzstan, Tajikistan, Turkmenistan and Armenia are **inland nodes** (INL_KAZ, …). Their overseas trade reaches the sea through land gateways:

- **Rail:** Russian rail to the Black Sea (Novorossiysk) and the Baltic (Ust-Luga); the Middle Corridor across the Caspian to Poti or to Mersin; China to Lianyungang; Iran to Bandar Abbas; for Armenia, Georgia to Poti.
- **Oil pipelines (Kazakh crude only):** CPC, Atyrau–Samara and BTC.

How routes, costs and capacities work:
- A gateway route is a land leg plus an existing sea route from the port's region.
- **Land cost:**
  - Rail = Middle Corridor (TITR) rate per tonne-km × km + port handling.
  - Pipeline = KazTransOil tariff per tonne-km × km.
  - The Caspian crossing costs 1/0.775 more, because ships load only 75–80%.
- **Capacities:** each gateway has one capacity row, with a shadow price as for the chokepoints. CPC (72.5 Mt) and BTC (2.2 Mt) are sourced. The Middle Corridor is 4.5 Mt, its 2024 peak. The others are observed flows × headroom.

Scenarios (all against the baseline S1): S2 Bosporus closed; S3 Russian rail −97% for dry bulk; S4 Hormuz closed; S5 Hormuz + Bab-el-Mandeb + S3; S6 = the same with the 2027 targets (Middle Corridor 10 Mt, Kazakh BTC 7 Mt).

Key results ([outputs/results_summary.md](outputs/results_summary.md)):
- **Validation:** the three largest gateways come in the observed order (CPC, Russian rail, Atyrau–Samara). CPC, the Middle Corridor and Iran are full at baseline.
- **Bosporus closed:**
  - Central Asia loses 0.95% of GDP (5.17 bn USD), Kazakhstan 1.60%. Before Phase 4c, Kyrgyzstan lost 9.17%.
  - The Middle Corridor's shadow price rises to 116 USD/t and BTC's to 279 USD/t.
  - The policy targets lower Central Asia's cost to 0.80% of GDP.
- **Hormuz closed:** the Iranian gateway is cut for all trade outside the Gulf (check passed).
- **Baseline unserved trade:** most of it is Kazakh dry bulk, 17.3 Mt. Its rail-plus-sea cost is above the lost-trade penalty, which is half its value.

## Limitations

The full list is in [SPEC.md §8](SPEC.md). Recorded so far:

- **Panama and ship size:** the largest ships (Capesize bulk carriers, VLCC tankers, ultra-large container vessels) cannot use the Panama Canal. Since the commodity classes, only a fixed share of each class may use Panama, but these shares are assumptions.
- **Europe ↔ US West Coast:** the US coast weights are the same for every trading partner, so part of Europe–US trade starts or ends on the US West Coast and crosses Panama (80 Mt per year at the Checkpoint 3 baseline). In reality most of it uses Atlantic and Gulf ports. Sensitivity run (SPEC §4.8): moving this trade to US_E / US_G (89.6 Mt before scaling) lowers the Panama closure value from 8.48 to 7.15 bn USD with the friction re-fitted, or to 6.90 bn USD with the friction kept at 2.88 USD/t.
- **Cape Horn / Magellan:** searoute's `chili` passage stands for both the Magellan Strait and Cape Horn, while PortWatch counts only the Magellan Strait, so modeled and observed tonnes are not comparable (reporting only).
- **One toll per canal:** each canal charges one average toll per tonne, while real tolls depend on ship type, size and load.
- **Australia at Sydney:** all Australian trade starts and ends at Sydney (region OCE), although most bulk exports (iron ore, LNG) leave from north-west Australia. Sea distances for Australian trade are therefore off.
- **Russia → China by sea:** all Russia → China trade is dropped as land trade (shared border), but part of it is seaborne (e.g. crude oil from western Russian ports via Suez and Malacca).
- **Air cargo:** precious stones and metals (HS 71) are dropped because they travel by air. Other high-value goods also travel by air but stay in the model as sea cargo, which raises their holding cost and their lost-trade penalty.
- **Southeast Asia routing:** when ships go around the Cape instead of through Suez, searoute sends Asia–Europe traffic through Sunda or Lombok instead of Malacca. The model therefore moves tonnes between the single straits that in reality mostly stay in Malacca, so the straits are compared as one group.
- **Fixed bilateral demand:** each country pair trades the same tonnes in every scenario; buyers cannot switch to another supplier. This is the main reason the model underestimates the rise in Cape of Good Hope traffic and misses the change in the Southeast Asian straits in 2026. A later phase will address it.
- **Continental Europe as land trade:** all trade inside continental Europe (without Ukraine and Norway) is dropped, although part of it may go by sea.
- **Bosporus fit:** demand is BACI 2024, but the observed Bosporus reference is the 2019–23 mean, which includes years when Ukraine's sea exports were disrupted. The fit table therefore also shows the observed 2024 tonnes. Before Phase 4c the model sent 529.7 Mt through the Bosporus (1.21 × the 2019–23 mean); with the Central Asian gateways it sends 459.2 Mt (1.05 × the 2019–23 mean, 1.06 × 2024).
- **Central Asian gateways (Phase 4c):** gateway capacities other than CPC and BTC are observed flows plus headroom, not engineering capacities. Russian, Chinese and Iranian rail costs use the Middle Corridor (TITR) rates per tonne-km, which exclude rolling stock and port charges. Each country trades from one or two representative points. Demand is fixed, so Kazakhstan cannot sell its oil to China instead of Europe. The 2026 restrictions come from news reports. Sea legs start at the region's main port (e.g. Constanța), not at the gateway port (e.g. Poti). Observed Middle Corridor and Lianyungang volumes include transit cargo of other countries, which the model does not carry.
- **Bypass pipelines:** EIA capacities are total, not spare. The model keeps them open at baseline and reports use and spare capacity. Only crude oil (HS 2709) may use them, but any crude of the pipeline's entry region can, while in reality only some exporters' crude reaches them. The tariff is an assumption.

## Data sources

- Chokepoint transits (data as of 2026-11-29) and port volumes: Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org).
- Bilateral trade: CEPII BACI, Gaulier, G. and Zignago, S. (2010), "BACI: International Trade Database at the Product-Level. The 1994-2007 Version", CEPII Working Paper 2010-23. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37
- Land borders: CEPII Gravity database (release V202211, variable `contig`), Conte, M., Cotterlaz, P. and Mayer, T. (2022), "The CEPII Gravity database", CEPII Working Paper 2022-05. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=8
- Sea routes: searoute (Python package, version 1.6.2), https://github.com/genthalili/searoute-py
- Canal tolls and cargo: Suez Canal Authority, 2022 transit revenue (as reported by Hellenic Shipping News, Jan 2023) and Navigation Report 2022 (cargo tonnes); Panama Canal Authority, FY2023 traffic statistics, https://pancanal.com/wp-content/uploads/2023/11/01-Panama-Canal-Traffic.pdf. Neopanamax lock limits: Panama Canal Authority, https://pancanal.com/en/?p=11957
- Freight rates (2023 snapshots, see `config.yaml`): Argus Media (Capesize C5/C3, VLCC Ras Tanura–Ningbo), S&P Global Commodity Insights (VLCC TD3C, five-year average 11.74 USD/t), Drewry World Container Index (composite, central value; route Shanghai–Rotterdam, lower bound). Container payload per TEU: Eurostat tables mar_mg_am_cwhc and mar_mg_am_cvh. Details and links: [docs/parameters.md](docs/parameters.md).
- Bypass pipelines: U.S. Energy Information Administration, "World Oil Transit Chokepoints" (last updated 3 March 2026), https://www.eia.gov/international/analysis/special-topics/World_Oil_Transit_Chokepoints. Barrels per tonne: OPEC Secretariat, "Conversion Factors (volume to mass and vice versa)", Joint APEC-JODI Workshop, Tokyo, June 2019, https://www.jodidata.org/_resources/files/events/joint-apec-jodi-training-workshop-on-oil-and-gas-statistics/04.-conversion-factors-volume-to-mass-and-vice-versa.pdf
- KZT/USD exchange rate (2025 average, 521.59 tenge per US dollar, for Phase 4c): National Bank of Kazakhstan, official exchange rates, annual averages 2025 (published 5 January 2026), https://nationalbank.kz/file/download/115791
- Central Asian gateways (Phase 4c): the sources listed in [docs/central_asia_gateways.md](docs/central_asia_gateways.md) §3. These are TITR wagon tariffs 2026 (https://middlecorridor.com/images/tariffs/2026/6-en-fix.pdf), the KTZ HKEX filing (2025 freight revenue), KazTransOil tariffs and volumes, Interfax, Times of Central Asia, Astana Times, Daryo, S&P Global, Caliber, OilPrice, DKNews, Qazinform, Eurasianet, Georgia Today and index1520. Coordinates: Wikipedia (Atyrau, Karaganda, Erzurum, Xi'an) and the World Bank country API (capital cities); gateway ports from the IMF PortWatch ports database.
- GDP: World Bank, World Development Indicators, NY.GDP.MKTP.CD (GDP, current US$). https://data.worldbank.org/indicator/NY.GDP.MKTP.CD
- GDP of Taiwan: International Monetary Fund, World Economic Outlook, October 2026, NGDPD (GDP, current prices, billions of US$). https://www.imf.org/external/datamapper/NGDPD
