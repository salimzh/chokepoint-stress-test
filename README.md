# Chokepoint Stress-Test

An open linear-programming model of global seaborne trade and an interactive stress test of its maritime chokepoints. It uses IMF PortWatch ship transits, CEPII BACI bilateral trade for 2024 and searoute sea routes.

![Change in social cost when a chokepoint closes for a year](outputs/figures/closure_decomposition.png)

## The question

Which maritime chokepoints can the world route around, and which can it not? For each chokepoint (Hormuz, Bab-el-Mandeb, Suez, Panama, Malacca, Gibraltar, the Bosporus), the project asks:
- What does it cost the world per year if the chokepoint closes or loses part of its capacity?
- Is that cost mostly **rerouting** (longer, dearer routes: the chokepoint is *substitutable*), or mostly **lost trade** (goods that can no longer be shipped: *non-substitutable*)?
- Who pays, as a share of GDP? This includes the land-locked Central Asian countries, which reach the sea only through a few land gateways.

## Main results

(Main model, 2024 trade; all numbers in [outputs/results_summary.md](outputs/results_summary.md).)

1. **Hormuz and the Bosporus are non-substitutable.** Closing Hormuz for a year raises the social cost by 579.9 bn USD, 100% of it lost trade: 1,324 Mt of trade cannot be shipped: Hormuz carries 1,468 Mt at baseline, and the bypass pipelines (East-West, Abu Dhabi, Goreh–Jask) have room for only 249 Mt. Closing the Bosporus costs 167.8 bn USD, 98% of it lost trade.
2. **Gibraltar, Bab-el-Mandeb, Suez, Panama and Malacca are substitutable.** Their closures cost 57.1, 37.7, 33.7, 11.5 and 7.0 bn USD, almost all of it rerouting (Gibraltar: 17% lost trade). No closure is borderline. The classes stay the same in 33 of 35 sensitivity runs.
3. **Out-of-sample validation.** The model reproduces the direction of the 2024 Red Sea rerouting (Suez down, the Cape of Good Hope up; 3 of 3 signs right, mean absolute error 23 percentage points). It underestimates the rise at the Cape and misses the rise in the Southeast Asian straits in 2026 (2 of 3 signs right).
4. **Who pays.** A Hormuz closure costs the United Arab Emirates, Bahrain, Iraq, Kuwait and Qatar 16–19% of GDP. A Bosporus closure costs Ukraine 12.6% and Central Asia 1.17% of GDP (Kazakhstan 1.94%). Kazakhstan's BTC pipeline capacity is then worth 320 USD per tonne, the value of BTC as insurance.
5. **Robustness: supplier switching.** In a model where crude-oil importers may switch suppliers (Model S, with the ban on Russian crude imports and calibrated to reproduce the 2024 pattern), the closure costs are 0–18% lower and no chokepoint changes class.

## Method (overview)

- **Trade:** BACI 2024 bilateral trade, aggregated to 28 coastal regions and 6 Central Asian inland nodes and split into three classes (liquid bulk, dry bulk, general cargo). Demand is fixed: each region pair must ship its 2024 tonnes, or the tonnes count as lost trade.
- **Routes:** for each region pair, a few candidate sea routes (searoute), routes through bypass pipelines around Hormuz and Suez (crude oil only), and land gateways for Central Asia (rail and pipelines to the Black Sea, the Baltic, the Caspian and the Middle Corridor, China and Iran).
- **Costs per tonne:** shipping by class × distance, canal tolls, the holding cost of the cargo's value while it travels, Panama friction, pipeline tariffs and land costs. Lost trade costs the cheapest delivery cost plus half the cargo's value.
- **Capacities:** the 99th percentile of each chokepoint's daily PortWatch tonnes (2019 to October 2023) × 365; sourced capacities for the pipelines and gateways.
- **The LP** chooses the tonnes on every route at the lowest total cost. Its dual prices are the **shadow prices**: what one more tonne of capacity would save.
- **Calibration (in-sample):** one scale factor s, so that modeled tonnes through Malacca, Suez and Panama match PortWatch; one Panama friction f, so that the Panama flow matches. **Validation (out-of-sample):** the 2024 Red Sea crisis and the 2026 Hormuz and Bab-el-Mandeb disruptions.
- **Scenarios:** every closure, combined closures, value curves (capacity 100% → 0%), country incidence, Central Asian scenarios, and a sensitivity analysis.

The full formulation, with duality and value curves, is in [docs/model.md](docs/model.md). An interactive app lets you close chokepoints yourself ([below](#the-app)).

## Method in detail

### Data download (Phase 1)

Raw downloads are cached in `data/raw/` and are never downloaded twice.

**PortWatch data as of 2026-11-29.** The project uses one frozen PortWatch snapshot (downloaded 2026-12-05, last day 2026-11-29; `portwatch.data_as_of` in [config.yaml](config.yaml)). It is not re-downloaded.

GDP is each country's latest available World Bank value; its year is in `gdp_year`, and values older than 2023 are flagged `stale`. Taiwan, which the World Bank does not cover, uses the IMF World Economic Outlook (column `source`).

Field names and units: [docs/data_dictionary.md](docs/data_dictionary.md).

### Regions and routes (Phase 2)

Regions and country assignments: [regions.yaml](regions.yaml). Countries with several coasts (`country_splits` in [config.yaml](config.yaml)) are split over regions in proportion to their 2024 port tonnes from IMF PortWatch: export tonnes for their exports, import tonnes for their imports. Each port goes to the region closest by sea ([data/processed/split_ports.csv](data/processed/split_ports.csv)).

### Demand, costs and the LP (Phase 3)

Demand is split into three commodity classes by HS code (SPEC §3.6): liquid bulk (HS 27: crude oil, petroleum products, LNG), dry bulk (ores, minerals, coal, grain, oilseeds, fertilizers and a few other bulk products) and general cargo (everything else). Each class has its own shipping cost per tonne-mile, its own value per tonne, and a share of tonnes that fits the Neopanamax locks: only that share of each pair's trade may use the Panama Canal. Results are reported by class, and split into energy and non-energy: energy is all of HS 27 except electricity, coal and petroleum coke included, whatever their class.

Trade that cannot be shipped is "unserved" and costs a lost-trade penalty per tonne. Since the Checkpoint 4c review the penalty is a **revealed-preference floor**: the cost of the pair's cheapest route at baseline + 0.5 × its value per tonne. A trade seen at baseline must be worth at least what it costs to deliver, so at baseline every pair is shipped unless a capacity row stops it.

Before the imputation of missing quantities, a few BACI flows with impossible tonnages are fixed: a flow of at least 1 Mt priced below 0.2 × the median price of its HS6 product gets tonnes = value / median price (`quantity_cleaning` in config.yaml). One example is UAE → Thailand crude oil, reported as 151.7 Mt at 97 USD/t. Electricity (HS 2716) moves by cable and is dropped. Precious stones, precious metals and jewellery (HS 71) travel by air and are dropped too: 0.58 Mt, but 0.735 trillion USD.

Trade between neighbours (shared land border), inside the EU and inside the Eurasian Economic Union is dropped as mostly land/pipeline trade (`land_pairs` in config.yaml), except India–China and China–Pakistan, which trade port to port. Trade inside **continental Europe** is dropped too (`ASSUMPTION`): both countries among the EU members, Moldova, Belarus, the Western Balkans (Albania, Bosnia and Herzegovina, Montenegro, North Macedonia, Serbia; BACI has no Kosovo code), and Switzerland. Ukraine and Norway are not in this list. Ukraine's trade with non-neighbouring EU countries goes mainly by sea through the Black Sea and the Bosporus (trade with its neighbours is already dropped by the land-border rule). Norway → Poland is mostly crude oil (78% of its 13.4 Mt in BACI 2024), which goes by tanker. Since Phase 4c, trade of the five Central Asian countries with China or Russia is dropped too (land and pipeline trade, e.g. Turkmen gas to China). Tolls are treated as transfers: every solution reports shipper cost (with tolls), real resource cost (without tolls) and toll revenue for Egypt (Suez) and Panama. Outputs: [outputs/tables/baseline_fit.csv](outputs/tables/baseline_fit.csv), [outputs/tables/baseline_flows_by_class.csv](outputs/tables/baseline_flows_by_class.csv), [outputs/tables/baseline_costs_by_class.csv](outputs/tables/baseline_costs_by_class.csv), [outputs/figures/baseline_fit.png](outputs/figures/baseline_fit.png).

Model chokepoints are compared with PortWatch (2019-01 to 2023-10 mean). The Bosporus is also compared with its observed 2024 tonnes, because demand is BACI 2024 while the 2019–23 mean includes years when Ukraine's sea exports were disrupted: modeled 456.8 Mt vs 436.5 Mt (2019–23 mean, ratio 1.05) and 433.4 Mt (2024, ratio 1.05). searoute's `sunda` is compared with Sunda + Lombok combined. Malacca + Sunda + Lombok together are reported as the **Southeast Asian straits**; this group is the main comparison, the single straits come second (see Limitations). `chili` is labelled "Cape Horn / Magellan (searoute chili)" and is reporting only.

**Bypass pipelines** (SPEC §3.8, crude oil only, HS 2709). Oil can avoid Hormuz through the Saudi East-West pipeline (Gulf → Yanbu on the Red Sea) and the UAE Abu Dhabi pipeline (Gulf → Fujairah), together 4.7 million barrels per day, and through Iran's Goreh–Jask pipeline (0.3 million b/d). It can avoid Suez through SUMED (Red Sea → Mediterranean, 2.5 million b/d). Source: US EIA, *World Oil Transit Chokepoints*. Barrels become tonnes with 7.33 barrels per tonne (OPEC). A pipeline route is a sea leg, then the pipeline, then a sea leg; it never crosses the chokepoint the pipeline avoids. Each pipeline used adds a tariff of 5 USD/t (`ASSUMPTION`). The model uses the total EIA capacity and keeps the pipelines open at baseline, because Saudi exports from the Red Sea and UAE exports from Fujairah are real. Use and spare capacity at baseline ([outputs/tables/baseline_pipelines.csv](outputs/tables/baseline_pipelines.csv)): East-West + Abu Dhabi 96.0 of 234.0 Mt/yr used (138.1 spare), Goreh–Jask 0 of 14.9 Mt/yr, SUMED 119.6 of 124.5 Mt/yr (4.9 spare). For comparison, BACI records 90.2 Mt of Saudi crude exports from the Red Sea region and 32.7 Mt of UAE crude exports from the Gulf of Oman region (before scaling).

Cost parameters and their sources are in [config.yaml](config.yaml) (`costs`). [docs/parameters.md](docs/parameters.md) lists, for every parameter, the exact number found, its source, its date and whether it was read on the page or only in a search summary. Each canal's toll per tonne is its official toll revenue divided by its official cargo tonnage: Suez 6.79 USD/t (2022) and Panama 11.53 USD/t (FY2023). The shipping costs per tonne-mile are ranges built from 2023 freight-rate snapshots (single days; no free annual averages exist). The Panama-eligible shares have no public source. Both are `ASSUMPTION` and are varied in the sensitivity analysis (SPEC §4.8).

**Calibration (in-sample) and validation (out-of-sample).** Two numbers are fitted to data, both on the pre-crisis baseline (2019-01 to 2023-10) only ([outputs/tables/calibration.csv](outputs/tables/calibration.csv)):

- **Scale factor s = 1.262.** It multiplies all demand so that modeled tonnes through Malacca + Suez + Panama equal PortWatch (3,858 Mt per year). The pipeline and Central Asian gateway capacities do not grow with demand, so s is found by repeating s ← s × observed / modeled until it stops changing.
- **Panama friction f = 2.88 USD per tonne.** It is added to every route through Panama and stands for waiting, slot reservation and draft costs. It is chosen so that the modeled baseline Panama flow (323.0 Mt) matches PortWatch (321.7 Mt).

No other chokepoint is calibrated. The 2024 Red Sea / Panama drought and the 2026 Hormuz / Bab-el-Mandeb disruptions are not used to choose any number, so the Phase 4 validations are out-of-sample tests.

The modeled toll revenue is compared with the canals' official revenue as a **sanity check only**: Suez 8.60 bn USD modeled vs 8.00 bn official (ratio 1.08), Panama 3.72 vs 3.35 bn (1.11). The canal authorities' cargo tonnage and PortWatch disagree: Suez 1,177 Mt (2022) vs PortWatch 1,001 Mt; Panama 290 Mt (FY2023) vs 322 Mt.

### Validation and scenarios (Phase 4)

Every scenario starts from the calibrated baseline and changes only chokepoint capacities.

- **Validation A** (2024): Bab-el-Mandeb and Panama (drought) are capped at their observed 2024 change.
- **Validation B** (2026): stage 1 caps Hormuz and Bab-el-Mandeb at their observed change from 2026-03-02 to 2026-07-19, stage 2 from 2026-07-20 to the last PortWatch day.
- **Which chokepoints are capped.** In each validation window, every chokepoint whose observed change (against 2019-01 to 2023-10) is beyond ±20% is also capped, except the ones being compared: Suez, the Cape of Good Hope and the Southeast Asian straits (`scenarios.auto_cap` in config.yaml). This adds the Bosporus (−48.4%) to stage 2 of validation B; it adds nothing to validation A or stage 1.
- **How a cap is set.** Main method (*relative cap*): the model's own baseline flow × (1 + observed % change since 2019-01 to 2023-10). Robustness check (*absolute cap*): the observed tonnes in the window. Both are reported.
- **Two reference periods.** Observed changes are shown against the 2019-01 to 2023-10 mean and against Jan–Oct 2023 (the last months before the crisis), to separate trade growth from rerouting.
- **Closure value:** each capacitated chokepoint is closed one at a time. Each closure cost is split into **rerouting cost** (extra real cost of the trade still shipped), **value of lost trade** (penalty × tonnes no longer shipped) and **saved shipping** (the shipping cost of that lost trade, no longer paid). Net lost trade = value of lost trade − saved shipping, so rerouting + net lost trade = the social cost change. The **substitutability index** is the lost-trade share, net lost trade / social cost change, from 0% (all the cost is rerouting) to 100% (all the cost is lost trade). It is reported for every scenario. A chokepoint is **non-substitutable** when the index is above 50%, and **substitutable** otherwise. A result whose index is within 5 percentage points of 50% (45% to 55%) is flagged **borderline** in every table, because a small change in the inputs could flip its class. The formulas are in [docs/model.md](docs/model.md). (The older rule, comparing the cost per tonne with the rerouting premium and the penalty on a log scale, is kept only as a robustness note; it agrees with the new rule in every main scenario and differs in 3 of the 252 sensitivity closures. Since Phase 4c, an index outside [0, 1] is clipped and flagged `index_clipped`: a closure can free room on a row that binds at baseline, so a part can be negative. Approved at the Checkpoint 4c review.)
- **Value curves:** capacity goes from 100% to 0% in 10% steps.
- **Combined scenarios:** Hormuz + Bab-el-Mandeb; Suez + Panama; Malacca alone.
- **Country incidence:** each pair's cost change is shared 50/50 between exporters and importers, by BACI value. Lost toll revenue goes to Egypt and Panama. Kazakhstan, Kyrgyzstan, Tajikistan, Turkmenistan, Uzbekistan and Armenia are in [incidence.csv](outputs/tables/incidence.csv). Since Phase 4c they reach the sea through their land gateways (below), no longer only through the Black Sea; since the Checkpoint 4c review their rows are final (`provisional` = False).

Tables are in [outputs/tables/](outputs/tables/) (described in [docs/data_dictionary.md](docs/data_dictionary.md) §5). The sensitivity analysis also varies each class's freight rate over its sourced range and at ×0.5 / ×1.5 of its central value, the lost-trade factor (0.25, 0.75, 1.0; base 0.5), the pipeline tariff (×0.5, ×1.5), the pipeline capacity (×0.5) and a run without pipelines. Figures: [validation_redsea.png](outputs/figures/validation_redsea.png), [validation_2026.png](outputs/figures/validation_2026.png), [value_curves.png](outputs/figures/value_curves.png). Key numbers: [outputs/results_summary.md](outputs/results_summary.md).

### Central Asian gateways (Phase 4c)

Specification: [docs/central_asia_gateways.md](docs/central_asia_gateways.md). Kazakhstan, Uzbekistan, Kyrgyzstan, Tajikistan, Turkmenistan and Armenia are **inland nodes** (INL_KAZ, …). Their overseas trade reaches the sea through land gateways:

- **Rail:** Russian rail to the Black Sea (Novorossiysk) and the Baltic (Ust-Luga); the Middle Corridor across the Caspian to Poti or to Mersin; China to Lianyungang; Iran to Bandar Abbas; for Armenia, Georgia to Poti.
- **Oil pipelines (Kazakh crude only):** CPC, Atyrau–Samara and BTC.

How routes, costs and capacities work:
- A gateway route is a land leg plus an existing sea route from the port's region.
- **Land cost:**
  - Rail = Middle Corridor (TITR) rate per tonne-km × km + port handling.
  - Pipeline = KazTransOil tariff per tonne-km × km.
  - The Caspian crossing costs 1/0.775 more, because ships load only 75–80%.
  - Holding cost on the rail leg (since the Checkpoint 4c review): the cargo's value × 0.025% per day × days on land (TITR transit time where there is one, otherwise km / 261.2 km per day). Pipelines: none.
- **Capacities:** each gateway has one capacity row, with a shadow price as for the chokepoints. CPC (72.5 Mt) and BTC (2.2 Mt) are sourced. The Middle Corridor is 4.5 Mt, its 2024 peak. The others are observed flows × headroom.

Scenarios (all against the baseline S1): S2 Bosporus closed; S3 Russian rail −97% for dry bulk; S4 Hormuz closed; S5 Hormuz, Bab-el-Mandeb and the Bosporus at their observed late-2026 levels (the caps of validation B, stage 2) + S3; S5-full (Hormuz and Bab-el-Mandeb fully closed, Bosporus open) + S3; S6 = the same with the 2027 targets (Middle Corridor 10 Mt, Kazakh BTC 7 Mt). The sensitivity analysis includes a run without the scale factor for Central Asian trade (s = 1 for the inland nodes). Kazakhstan ships some oil through BTC although it costs more than CPC, to diversify; the BTC shadow price with the Bosporus closed is reported as the value of that insurance.

Key results ([outputs/results_summary.md](outputs/results_summary.md)):
- **Validation:** all seven gateways come in the observed order (CPC, Russian rail, Atyrau–Samara, Lianyungang, Iran, Middle Corridor, BTC). CPC, Russian rail, Lianyungang, Iran and the Middle Corridor are full at baseline. Kazakh coal via Russian ports: 7.68 Mt modeled vs 11.7 Mt observed (13.07 Mt with s = 1 for the inland nodes).
- **Bosporus closed:**
  - Central Asia loses 1.17% of GDP (6.33 bn USD), Kazakhstan 1.94%.
  - The Middle Corridor's shadow price rises from 70.53 to 155.78 USD/t. BTC's is 320.16 USD/t: the value of BTC as insurance for Kazakhstan.
  - The policy targets lower Central Asia's cost to 0.95% of GDP (5.19 bn USD).
- **S5 (Hormuz, Bab-el-Mandeb and the Bosporus at their observed 2026 levels + Russian rail restricted):** Central Asia loses 0.22% of GDP; S5-full (Hormuz and Bab-el-Mandeb fully closed, Bosporus open) 0.10%. S5-full is not the worst case for Central Asia, because S5 also caps the Bosporus.
- **Hormuz closed:** the Iranian gateway is cut for all trade outside the Gulf (check passed).
- **Baseline unserved trade (a result):** Central Asian dry-bulk exports are gateway-capacity constrained at baseline. 11.83 Mt cannot be served, all of it Central Asian trade (11.18 of 23.33 Mt Kazakh dry bulk), because every gateway it could use is full. This is consistent with the 2026 reports of Russian rail bottlenecks. With the penalty floor no other trade is unserved at baseline. The result depends on the headroom assumption: with s = 1 for the inland nodes 2.39 Mt; with headroom ×2 0.02 Mt.
- **Atyrau–Samara carries nothing with s = 1:** BACI 2024 Kazakh crude (65.1 Mt) is below the 2025 level (75.3 Mt through the three pipelines) and below CPC's capacity (72.5 Mt), so CPC alone is enough.

### Supplier switching for crude oil: Model S, a robustness check (Phase 4d)

Until Phase 4c every exporter–importer pair ships its own baseline tonnes ("Model F", fixed demand). In **Model S** an importer of crude oil (HS 2709 only) may buy from any exporter, on the existing routes. Each exporter can sell at most its baseline exports. Tonnes up to the baseline bilateral volume pay nothing extra; new or larger relationships pay a **switching premium δ = 9.47 USD/t**, the 2024 average gap between the Brent and Dubai prices (World Bank Pink Sheet). It stands for the cost of running a refinery on another crude grade. δ is taken from the source, not tuned to the 2026 observations.

After the Checkpoint 4d review Model S has two more parts:
- **Sanctions:** the EU, the UK, the US and Canada ban imports of Russian seaborne crude (EU: Council Regulation (EU) 2022/879, from 5 December 2022; UK: SI 2022/850, start date brought forward to 5 December 2022 by SI 2022/1122; US: Executive Order 14066 of 8 March 2022, 87 FR 13625; Canada: SOR/2022-52, 10 March 2022). In the model they cannot start or expand buying Russian crude. The pipeline crude that BACI still records (Hungary, Slovakia, Czech Republic) stays. The ban follows the country of origin: Kazakh crude shipped through the CPC pipeline from Novorossiysk is not Russian and is not banned in the model (US: OFAC FAQ 1020, March 2022; EU: Art. 3m(3)(c) of Regulation 833/2014; UK: uncertain, see the limitations; tested in `tests/test_model.py`).
- **Calibrated pair terms:** without them Model S does not reproduce the 2024 trade pattern. The terms are the smallest cost adjustments per exporter–importer pair that make the BACI 2024 crude pattern the optimal solution at baseline (inverse optimization).

**Model F stays the main model; Model S is a robustness check.** Formulas: [docs/model.md](docs/model.md) §11. Tables: `outputs/tables/switching_*.csv` ([docs/data_dictionary.md](docs/data_dictionary.md) §7).

Key results ([outputs/results_summary.md](outputs/results_summary.md)):
- **Baseline check:** with sanctions but without the terms ("S0"), 414.6 Mt (18.8%) of crude changes supplier at baseline. With the terms, Model S reproduces the BACI pattern exactly. 274 of 1,123 exporter–importer pairs get a nonzero term; the tonne-weighted mean size is 2.55 USD/t.
- **Validation B (2026):** the Cape rises by +31.6% / +37.3% in Model S against +23.5% / +30.7% in Model F (observed +102.4% / +82.4%). The Southeast Asian straits still have the wrong sign (−11.6% / −14.7%; observed +20.4% / +19.1%). Mean absolute error 37.1 / 33.9 pp against 40.7 / 36.7 pp.
- **Validation A (Red Sea 2024), reported as it is:** the fit is a little worse in Model S (24.5 against 23.1 pp; 2 of 3 signs right against 3 of 3). Model S targets crude re-sourcing, which mattered in 2026, not in 2024.
- **Closures:** the social cost is a little lower in Model S for every closure (Hormuz 571.47 vs 579.93 bn USD; Gibraltar 46.64 vs 57.07 bn USD). No chokepoint changes class.

## Data sources and licences

### Licences

- **CEPII BACI** (bilateral trade 2024, HS22, version V202601): [Etalab Open Licence 2.0](https://www.etalab.gouv.fr/wp-content/uploads/2018/11/open-licence.pdf). Cite: Gaulier, G. and Zignago, S. (2010), "BACI: International Trade Database at the Product-Level. The 1994-2007 Version", CEPII Working Paper 2010-23. [CEPII BACI page](https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37).
- **IMF PortWatch** (chokepoint transits, ports, port volumes): made by the IMF and the University of Oxford, based on AIS ship-position data from the UN Global Platform. Used under the [IMF terms of use](https://www.imf.org/external/terms.htm). Required citation: "Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org)." The IMF World Economic Outlook (GDP of Taiwan) is used under the same terms.
- **CEPII Gravity** (land borders, release V202211): [Etalab Open Licence 2.0](https://www.etalab.gouv.fr/wp-content/uploads/2018/11/open-licence.pdf). Cite: Conte, M., Cotterlaz, P. and Mayer, T. (2022), "The CEPII Gravity database", CEPII Working Paper 2022-05. [CEPII Gravity page](https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=8).
- **World Bank** (World Development Indicators: GDP; Commodity Price Data, the Pink Sheet: Brent and Dubai prices): used under the World Bank's [terms of use for datasets](https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets), with attribution to the World Bank.
- **U.S. Energy Information Administration (EIA)** ("World Oil Transit Chokepoints", bypass pipeline capacities): U.S. government publications are in the public domain ([EIA copyright and reuse](https://www.eia.gov/about/copyrights_reuse.php)). Source: U.S. Energy Information Administration (3 March 2026).
- **The files in `data/processed/` are derived from these sources**: cleaned, aggregated and joined by the scripts in `src/`. PortWatch: `chokepoints.csv`, `chokepoints_daily.csv`, `ports.csv`, `port_volumes.csv`. BACI: `demand.csv`, `demand_countries.csv`. Gravity: `contig_pairs.csv`. World Bank and IMF: `gdp.csv`. World Bank Pink Sheet: `crude_spread_2024.csv`. The other files combine these with searoute sea routes and the parameters in [config.yaml](config.yaml). Every column is described in [docs/data_dictionary.md](docs/data_dictionary.md). The original downloads (`data/raw/`) are not in the repository.

### All sources

- Chokepoint transits (data as of 2026-11-29) and port volumes: Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org).
- Bilateral trade: CEPII BACI, Gaulier, G. and Zignago, S. (2010), "BACI: International Trade Database at the Product-Level. The 1994-2007 Version", CEPII Working Paper 2010-23. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37
- Land borders: CEPII Gravity database (release V202211, variable `contig`), Conte, M., Cotterlaz, P. and Mayer, T. (2022), "The CEPII Gravity database", CEPII Working Paper 2022-05. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=8
- Sea routes: searoute (Python package, version 1.6.2), https://github.com/genthalili/searoute-py
- Canal tolls and cargo: Suez Canal Authority, 2022 transit revenue (as reported by Hellenic Shipping News, Jan 2023) and Navigation Report 2022 (cargo tonnes); Panama Canal Authority, FY2023 traffic statistics, https://pancanal.com/wp-content/uploads/2023/11/01-Panama-Canal-Traffic.pdf. Neopanamax lock limits: Panama Canal Authority, https://pancanal.com/en/?p=11957
- Freight rates (2023 snapshots, see `config.yaml`): Argus Media (Capesize C5/C3, VLCC Ras Tanura–Ningbo), S&P Global Commodity Insights (VLCC TD3C, five-year average 11.74 USD/t), Drewry World Container Index (composite, central value; route Shanghai–Rotterdam, lower bound). Container payload per TEU: Eurostat tables mar_mg_am_cwhc and mar_mg_am_cvh. Details and links: [docs/parameters.md](docs/parameters.md).
- Bypass pipelines: U.S. Energy Information Administration, "World Oil Transit Chokepoints" (last updated 3 March 2026), https://www.eia.gov/international/analysis/special-topics/World_Oil_Transit_Chokepoints. Barrels per tonne: OPEC Secretariat, "Conversion Factors (volume to mass and vice versa)", Joint APEC-JODI Workshop, Tokyo, June 2019, https://www.jodidata.org/_resources/files/events/joint-apec-jodi-training-workshop-on-oil-and-gas-statistics/04.-conversion-factors-volume-to-mass-and-vice-versa.pdf
- Brent and Dubai crude prices, monthly 2024 (Phase 4d switching premium): World Bank Commodity Price Data (The Pink Sheet), monthly prices, updated 2 December 2026, https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx (linked from https://www.worldbank.org/en/research/commodity-markets)
- KZT/USD exchange rate (2025 average, 521.59 tenge per US dollar, for Phase 4c): National Bank of Kazakhstan, official exchange rates, annual averages 2025 (published 5 January 2026), https://nationalbank.kz/file/download/115791
- Central Asian gateways (Phase 4c): the sources listed in [docs/central_asia_gateways.md](docs/central_asia_gateways.md) §3. These are TITR wagon tariffs 2026 (https://middlecorridor.com/images/tariffs/2026/6-en-fix.pdf), the KTZ HKEX filing (2025 freight revenue), KazTransOil tariffs and volumes, Interfax, Times of Central Asia, Astana Times, Daryo, S&P Global, Caliber, OilPrice, DKNews, Qazinform, Eurasianet, Georgia Today and index1520. Coordinates: Wikipedia (Atyrau, Karaganda, Erzurum, Xi'an) and the World Bank country API (capital cities); gateway ports from the IMF PortWatch ports database.
- GDP: World Bank, World Development Indicators, NY.GDP.MKTP.CD (GDP, current US$). https://data.worldbank.org/indicator/NY.GDP.MKTP.CD
- GDP of Taiwan: International Monetary Fund, World Economic Outlook, October 2026, NGDPD (GDP, current prices, billions of US$). https://www.imf.org/external/datamapper/NGDPD

## How to run

### Setup

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

[requirements.txt](requirements.txt) pins the exact package versions used (Python 3.12).

### Everything at once

```bash
python run_all.py           # every step below, in order, from data/raw/ (about 35 minutes on a laptop)
python run_all.py --quick   # the same without the two long sensitivity analyses (about 15 minutes)
```

[run_all.py](run_all.py) runs each script in its own process and stops at the first error. The download scripts read their cache in `data/raw/`: with a complete `data/raw/`, nothing is downloaded and the results are reproduced exactly. `data/raw/` is not in git (it is large); on a fresh copy the download scripts fetch the data, which needs internet. The PortWatch snapshot is frozen at 2026-11-29 (`portwatch.data_as_of` in [config.yaml](config.yaml)); a new download would give newer data.

### One step at a time

Run from the project folder, in this order:

| Step | Command | What it writes |
|---|---|---|
| 1 | `python src/download_portwatch.py` | IMF PortWatch chokepoints, ports and 2024 port volumes → `data/processed/` |
| 2 | `python src/download_baci.py` | CEPII BACI (HS22, V202601, year 2024) → `data/raw/baci/` |
| 3 | `python src/download_gdp.py` | GDP (World Bank; IMF for Taiwan) → `data/processed/gdp.csv` |
| 4 | `python src/regions.py` | country → region mapping → `data/processed/country_to_region.csv` |
| 5 | `python src/routes.py` | route checks, candidate routes → `data/processed/routes.csv`, map `outputs/figures/route_check.png` (`--checks-only`: checks only) |
| 6 | `python src/download_gravity.py` | CEPII Gravity land borders → `data/processed/contig_pairs.csv` |
| 7 | `python src/demand.py` | region-pair demand → `data/processed/demand.csv` |
| 8 | `python src/pipelines.py` | bypass pipeline routes (for inspection) |
| 9 | `python src/gateways.py` | Central Asian land legs and gateway routes (for inspection) |
| 10 | `python src/model.py` | baseline LP, calibration (s, f), fit → `outputs/tables/baseline_*.csv`, `calibration.csv` |
| 11 | `python src/scenarios.py` | validations, closures, value curves, combined scenarios, incidence |
| 12 | `python src/sensitivity.py` | sensitivity analysis of SPEC §4.8 (long) |
| 13 | `python src/central_asia.py` | Central Asian scenarios, gateway validation and sensitivity (`--quick`: without the sensitivity) |
| 14 | `python -I src/download_pinksheet.py` | World Bank Pink Sheet → Brent–Dubai spread 2024 (`-I`: a downloaded spreadsheet is read in isolated mode) |
| 15 | `python src/switching.py` | Model S: baseline check, calibration, validations, closures, sensitivity |
| 16 | `python src/paper_assets.py` | final figures and tables (`final_*.csv`, `closure_decomposition.png`, `incidence_top.png`, `model_s_validation.png`, `central_asia.png`) |
| 17 | `python -m pytest tests -v` | the LP tests (SPEC §3.5–§3.8, Phase 4d) |

Every file and column is described in [docs/data_dictionary.md](docs/data_dictionary.md).

### The app

```bash
streamlit run app/streamlit_app.py      # then open http://localhost:8501
```

![The app with the "Hormuz + Bab-el-Mandeb 2026" preset](outputs/figures/app.png)

The app solves the main model (Model F) for your scenario and compares it with the baseline:
- **Sidebar:** the open capacity of each of the seven capacitated chokepoints (0–100%); the presets "Baseline", "Red Sea 2024", "Hormuz 2026" and "Hormuz + Bab-el-Mandeb 2026" (the caps of validations A and B); and two parameters, the shipping cost per tonne-mile (×0.5 to ×1.5) and the lost-trade factor (0.25 to 1.0). The scale factor s and the Panama friction f stay at their calibrated values.
- **Main area:** the change in total cost, the unserved trade (tonnes and value) and the lost-trade share with its class; a map with the regions, the chokepoints coloured by how full they are, and the 15 region pairs with the most rerouted tonnes; the 15 countries with the highest cost as a share of GDP; and the shadow prices of the capacity rows.
- **Speed:** the first start builds the network (about 15–35 s, once per server). After that, a change of the capacity sliders solves one LP in about 0.4–0.5 s; a change of the parameters solves two (about 1 s).
- It reads only files in the repository: `config.yaml`, `regions.yaml`, `data/processed/*.csv` and `outputs/tables/calibration.csv` (s and f). Nothing is downloaded.
- A link can choose the preset, e.g. `http://localhost:8501/?preset=Hormuz+2026`.

#### Deploy on Streamlit Community Cloud

1. Push the repository to GitHub, with `data/processed/`, `outputs/tables/calibration.csv`, `config.yaml`, `regions.yaml`, `requirements.txt` and `.streamlit/config.toml` (all are tracked; `data/raw/` is not needed).
2. Sign in at [share.streamlit.io](https://share.streamlit.io) with your GitHub account and click **Create app** → **Deploy a public app from GitHub**.
3. Repository: your fork of this repository; branch: `main`; main file path: `app/streamlit_app.py`.
4. Under **Advanced settings**, choose Python **3.12** (the version of `requirements.txt`). No secrets are needed.
5. Click **Deploy**. Community Cloud installs the packages of `requirements.txt` (repository root) and starts the app. The first visit builds the network; later visits use the cache until the app restarts.

## Limitations

The full list, with the decision behind each item, is in [SPEC.md §8](SPEC.md). The general limitations of the approach:

- **Aggregation to regions:** trade starts and ends at one representative port per region (and one or two origin points per Central Asian country), not at the real ports.
- **Fixed demand:** each region pair ships its 2024 tonnes in every scenario. There is no price response and no change in what is traded; trade that cannot be shipped is lost. Only the robustness check Model S lets crude-oil importers switch suppliers.
- **Linear costs:** the cost per tonne does not rise as a route gets busier (no freight-rate spikes, no economies of scale).
- **No port congestion or queueing:** capacities are hard limits per year. There are no waiting times, except the Panama friction.
- **Route avoidance is modeled as capacity caps:** a disruption (an attack, a drought, a blockade) is a lower capacity of the chokepoint, not a higher cost or risk premium.
- **AIS data uncertainty:** PortWatch tonnes are estimated from AIS ship positions and ship characteristics. Both the capacities and the observed changes in the validations carry that uncertainty.
- **BACI tonnage imputation:** BACI estimates missing quantities, and a few reported tonnages are impossible (fixed by the cleaning rule in "Demand, costs and the LP" above). The scale factor s absorbs the gap between BACI tonnes of goods and PortWatch tonnes of cargo.

Recorded during the project:

- **Panama and ship size:** the largest ships (Capesize bulk carriers, VLCC tankers, ultra-large container vessels) cannot use the Panama Canal. Since the commodity classes, only a fixed share of each class may use Panama, but these shares are assumptions.
- **Europe ↔ US West Coast:** the US coast weights are the same for every trading partner, so part of Europe–US trade starts or ends on the US West Coast and crosses Panama (80 Mt per year at the Checkpoint 3 baseline). In reality most of it uses Atlantic and Gulf ports. Sensitivity run (SPEC §4.8): moving this trade to US_E / US_G (89.6 Mt before scaling) lowers the Panama closure value from 8.48 to 7.14 bn USD with the friction re-fitted, or to 6.90 bn USD with the friction kept at 2.88 USD/t.
- **Cape Horn / Magellan:** searoute's `chili` passage stands for both the Magellan Strait and Cape Horn, while PortWatch counts only the Magellan Strait, so modeled and observed tonnes are not comparable (reporting only).
- **One toll per canal:** each canal charges one average toll per tonne, while real tolls depend on ship type, size and load.
- **Australia at Sydney:** all Australian trade starts and ends at Sydney (region OCE), although most bulk exports (iron ore, LNG) leave from north-west Australia. Sea distances for Australian trade are therefore off.
- **Russia → China by sea:** all Russia → China trade is dropped as land trade (shared border), but part of it is seaborne (e.g. crude oil from western Russian ports via Suez and Malacca).
- **Air cargo:** precious stones and metals (HS 71) are dropped because they travel by air. Other high-value goods also travel by air but stay in the model as sea cargo, which raises their holding cost and their lost-trade penalty.
- **Southeast Asia routing:** when ships go around the Cape instead of through Suez, searoute sends Asia–Europe traffic through Sunda or Lombok instead of Malacca. The model therefore moves tonnes between the single straits that in reality mostly stay in Malacca, so the straits are compared as one group.
- **Fixed bilateral demand:** each country pair trades the same tonnes in every scenario; buyers cannot switch to another supplier. The human's view was that this is the main reason the model underestimates the rise in Cape of Good Hope traffic and misses the change in the Southeast Asian straits in 2026. Phase 4d lets crude-oil importers switch suppliers (Model S, a robustness check); every other class keeps fixed demand. Model S raises the modeled Cape increase but does not reach the observed one.
- **Southeast Asian straits in 2026:** the model gives a fall (−14.4% / −16.7%), PortWatch a rise (+20.4% / +19.1% against 2019–23; still +3.8% / +2.6% against Jan–Oct 2023). Model S does not fix the sign. Two likely causes: re-sourcing of LNG and refined products after the Gulf closures (not modeled), and trade growth since 2019–23.
- **Model S calibration:** the terms are fitted at baseline and kept fixed in the scenarios. Japan is not treated as a banning country (no legal ban).
  - **Large terms on tiny pairs:** the largest terms (−300 to −41 USD/t) sit on 10 pairs with less than 100 t each (together less than 0.001 Mt). They are kept. Weighted by tonnes the terms are small: mean |t| 2.55 USD/t on baseline pairs, 20.2% of baseline tonnes with |t| > 5, and at most 18.71 USD/t on the 185 pairs with at least 1 Mt.
  - **δ = 0 (sensitivity run δ × 0):** the LP then has multiple optimal solutions (degeneracy): a pair's b-copy and e-copy cost the same, so the 2024 pattern is optimal but not unique. The solver returns another optimum, in which 1,411 Mt changes supplier at baseline. Reported as it is.
- **Sanctions and CPC crude:** the model does not ban Kazakh crude shipped through CPC for any of the four banning countries (origin rule).
  - **US and EU: confirmed.** OFAC FAQ 1020 says the US ban does not cover Kazakh-origin CPC crude. The EU exempts crude of third-country origin and non-Russian ownership that is only loaded in or transits Russia (Art. 3m(3)(c) of Regulation 833/2014; the Commission FAQ names Kazakhstan). The model does not check the owner.
  - **UK: uncertain.** The UK bans oil "consigned from Russia" (reg. 46Z4 of SI 2019/855), which on its face covers CPC loadings. A 2025 proposal to exempt CPC Blend with at most 15% Russian content was reported (Argus, 22 May 2025). UK General Licence INT/2026/9247168 allows dealings with Transneft for such crude, but it falls under the financial sanctions, not the import ban. The volumes are small: about 24,000 b/d in early 2025 (Argus), and 0.39 Mt of Kazakh crude to the UK in BACI 2024 (0.6% of Kazakh crude exports).
- **Continental Europe as land trade:** all trade inside continental Europe (without Ukraine and Norway) is dropped, although part of it may go by sea.
- **Bosporus fit:** demand is BACI 2024, but the observed Bosporus reference is the 2019–23 mean, which includes years when Ukraine's sea exports were disrupted. The fit table therefore also shows the observed 2024 tonnes. Before Phase 4c the model sent 529.7 Mt through the Bosporus (1.21 × the 2019–23 mean); with the Central Asian gateways, the penalty floor and the land holding cost it sends 456.8 Mt (1.05 × the 2019–23 mean, 1.05 × 2024).
- **Scale factor and Central Asia:** the scale factor s (fitted on Malacca, Suez and Panama) also scales Central Asian trade, which hardly uses these straits. Sensitivity: s = 1 for the inland nodes.
- **Central Asian gateways (Phase 4c):** gateway capacities other than CPC and BTC are observed flows plus headroom, not engineering capacities. Russian, Chinese and Iranian rail costs use the Middle Corridor (TITR) rates per tonne-km, which exclude rolling stock and port charges. Each country trades from one or two representative points. Demand is fixed, so Kazakhstan cannot sell its oil to China instead of Europe. The 2026 restrictions come from news reports. Sea legs start at the region's main port (e.g. Constanța), not at the gateway port (e.g. Poti). Observed Middle Corridor and Lianyungang volumes include transit cargo of other countries, which the model does not carry.
- **Druzhba pipeline crude goes by sea:** Russian crude to Hungary, Slovakia and the Czech Republic (11.5 Mt in BACI 2024) is not dropped as land trade (no shared border with Russia), so the model ships it by sea.
- **Bypass pipelines:** EIA capacities are total, not spare. The model keeps them open at baseline and reports use and spare capacity. Only crude oil (HS 2709) may use them, but any crude of the pipeline's entry region can, while in reality only some exporters' crude reaches them. The tariff is an assumption.

## Documentation

- [SPEC.md](SPEC.md): the specification, phase by phase, with every human decision.
- [docs/model.md](docs/model.md): the full mathematical formulation, duality and value curves.
- [docs/parameters.md](docs/parameters.md): every parameter with its exact source figure, date and how it was read.
- [docs/data_dictionary.md](docs/data_dictionary.md): every file and column.
- [docs/central_asia_gateways.md](docs/central_asia_gateways.md): the specification of the Central Asian gateways.
- [outputs/results_summary.md](outputs/results_summary.md): all key numbers.
