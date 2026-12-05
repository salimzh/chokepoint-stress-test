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
python src/model.py              # baseline LP: costs, capacities, scale factor, duals, fit
python -m pytest tests -v        # LP tests (SPEC §3.5, §3.6)
```

Demand is split into three commodity classes by HS code (SPEC §3.6): liquid bulk (HS 27: crude oil, petroleum products, LNG), dry bulk (ores, minerals, coal, grain, oilseeds, fertilizers and a few other bulk products) and general cargo (everything else). Each class has its own shipping cost per tonne-mile, its own value per tonne, and a share of tonnes that fits the Neopanamax locks: only that share of each pair's trade may use the Panama Canal. Results are reported by class, and split into energy and non-energy: energy is all of HS 27 except electricity, coal and petroleum coke included, whatever their class.

Before the imputation of missing quantities, a few BACI flows with impossible tonnages are fixed: a flow of at least 1 Mt priced below 0.2 × the median price of its HS6 product gets tonnes = value / median price (`quantity_cleaning` in config.yaml). One example is UAE → Thailand crude oil, reported as 151.7 Mt at 97 USD/t. Electricity (HS 2716) moves by cable and is dropped.

Trade between neighbours (shared land border), inside the EU and inside the Eurasian Economic Union is dropped as mostly land/pipeline trade (`land_pairs` in config.yaml), except India–China and China–Pakistan, which trade port to port. Tolls are treated as transfers: every solution reports shipper cost (with tolls), real resource cost (without tolls) and toll revenue for Egypt (Suez) and Panama. Outputs: [outputs/tables/baseline_fit.csv](outputs/tables/baseline_fit.csv), [outputs/tables/baseline_flows_by_class.csv](outputs/tables/baseline_flows_by_class.csv), [outputs/tables/baseline_costs_by_class.csv](outputs/tables/baseline_costs_by_class.csv), [outputs/figures/baseline_fit.png](outputs/figures/baseline_fit.png).

Model chokepoints are compared with PortWatch. searoute's `sunda` is compared with Sunda + Lombok combined. `chili` is labelled "Cape Horn / Magellan (searoute chili)" and is reporting only.

Cost parameters and their sources are in [config.yaml](config.yaml) (`costs`). [docs/parameters.md](docs/parameters.md) lists, for every parameter, the exact number found, its source, its date and whether it was read on the page or only in a search summary. Each canal's toll per tonne is its official toll revenue divided by its official cargo tonnage: Suez 6.79 USD/t (2022) and Panama 11.53 USD/t (FY2023). The shipping costs per tonne-mile are ranges built from 2023 freight-rate snapshots (single days; no free annual averages exist). The Panama-eligible shares have no public source. Both are `ASSUMPTION` and are varied in the sensitivity analysis (SPEC §4.8).

**Calibration (in-sample) and validation (out-of-sample).** Two numbers are fitted to data, both on the pre-crisis baseline (2019-01 to 2023-10) only ([outputs/tables/calibration.csv](outputs/tables/calibration.csv)):

- **Scale factor s = 1.179.** It multiplies all demand so that modeled tonnes through Malacca + Suez + Panama equal PortWatch.
- **Panama friction f = 4.61 USD per tonne.** It is added to every route through Panama and stands for waiting, slot reservation and draft costs. It is chosen so that the modeled baseline Panama flow (319.8 Mt) matches PortWatch (321.7 Mt).

No other chokepoint is calibrated. The 2024 Red Sea / Panama drought and the 2026 Hormuz / Bab-el-Mandeb disruptions are not used to choose any number, so the Phase 4 validations are out-of-sample tests.

The modeled toll revenue is compared with the canals' official revenue as a **sanity check only**. The canal authorities' cargo tonnage and PortWatch disagree: Suez 1,177 Mt (2022) vs PortWatch 1,001 Mt; Panama 290 Mt (FY2023) vs 322 Mt.

## Phase 4 — validation and scenarios

```bash
python src/scenarios.py      # validations A and B, closures, value curves, combined scenarios, incidence
python src/sensitivity.py    # SPEC §4.8: closure ranking under changed parameters (about 5 minutes)
```

Every scenario starts from the calibrated baseline and changes only chokepoint capacities.

- **Validation A** (2024): Bab-el-Mandeb and Panama (drought) are capped at their observed 2024 level.
- **Validation B** (2026): Hormuz is capped at its observed level from 2026-03-02, then Hormuz and Bab-el-Mandeb from 2026-07-20.
- **Closure value:** each capacitated chokepoint is closed one at a time.
- **Value curves:** capacity goes from 100% to 0% in 10% steps.
- **Combined scenarios:** Hormuz + Bab-el-Mandeb; Suez + Panama; Malacca alone.
- **Country incidence:** each pair's cost change is shared 50/50 between exporters and importers, by BACI value. Lost toll revenue goes to Egypt and Panama.

Tables are in [outputs/tables/](outputs/tables/) (described in [docs/data_dictionary.md](docs/data_dictionary.md) §5). Figures: [validation_redsea.png](outputs/figures/validation_redsea.png), [validation_2026.png](outputs/figures/validation_2026.png), [value_curves.png](outputs/figures/value_curves.png). Key numbers: [outputs/results_summary.md](outputs/results_summary.md).

## Limitations

The full list is in [SPEC.md §8](SPEC.md). Recorded so far:

- **Panama and ship size:** the largest ships (Capesize bulk carriers, VLCC tankers, ultra-large container vessels) cannot use the Panama Canal. Since the commodity classes, only a fixed share of each class may use Panama, but these shares are assumptions.
- **Europe ↔ US West Coast:** the US coast weights are the same for every trading partner, so part of Europe–US trade starts or ends on the US West Coast and crosses Panama (80 Mt per year at baseline). In reality most of it uses Atlantic and Gulf ports. Sensitivity run (SPEC §4.8): moving this trade to US_E / US_G (90.5 Mt before scaling) lowers the Panama closure value from 6.86 to 6.09 bn USD with the friction re-fitted, or to 5.52 bn USD with the friction kept at 4.61 USD/t.
- **Cape Horn / Magellan:** searoute's `chili` passage stands for both the Magellan Strait and Cape Horn, while PortWatch counts only the Magellan Strait, so modeled and observed tonnes are not comparable (reporting only).
- **One toll per canal:** each canal charges one average toll per tonne, while real tolls depend on ship type, size and load.
- **Australia at Sydney:** all Australian trade starts and ends at Sydney (region OCE), although most bulk exports (iron ore, LNG) leave from north-west Australia. Sea distances for Australian trade are therefore off.
- **Russia → China by sea:** all Russia → China trade is dropped as land trade (shared border), but part of it is seaborne (e.g. crude oil from western Russian ports via Suez and Malacca).

## Data sources

- Chokepoint transits (data as of 2026-11-29) and port volumes: Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org).
- Bilateral trade: CEPII BACI, Gaulier, G. and Zignago, S. (2010), "BACI: International Trade Database at the Product-Level. The 1994-2007 Version", CEPII Working Paper 2010-23. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37
- Land borders: CEPII Gravity database (release V202211, variable `contig`), Conte, M., Cotterlaz, P. and Mayer, T. (2022), "The CEPII Gravity database", CEPII Working Paper 2022-05. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=8
- Sea routes: searoute (Python package, version 1.6.2), https://github.com/genthalili/searoute-py
- Canal tolls and cargo: Suez Canal Authority, 2022 transit revenue (as reported by Hellenic Shipping News, Jan 2023) and Navigation Report 2022 (cargo tonnes); Panama Canal Authority, FY2023 traffic statistics, https://pancanal.com/wp-content/uploads/2023/11/01-Panama-Canal-Traffic.pdf. Neopanamax lock limits: Panama Canal Authority, https://pancanal.com/en/?p=11957
- Freight rates (2023 snapshots, see `config.yaml`): Argus Media (Capesize C5/C3, VLCC Ras Tanura–Ningbo), S&P Global Commodity Insights (VLCC TD3C), Drewry World Container Index (Shanghai–Rotterdam). Container payload per TEU: Eurostat tables mar_mg_am_cwhc and mar_mg_am_cvh. Details and links: [docs/parameters.md](docs/parameters.md).
- GDP: World Bank, World Development Indicators, NY.GDP.MKTP.CD (GDP, current US$). https://data.worldbank.org/indicator/NY.GDP.MKTP.CD
- GDP of Taiwan: International Monetary Fund, World Economic Outlook, October 2026, NGDPD (GDP, current prices, billions of US$). https://www.imf.org/external/datamapper/NGDPD
