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

Demand is split into three commodity classes by HS code (SPEC §3.6): liquid bulk (HS 27: crude oil, petroleum products, LNG), dry bulk (ores, minerals, coal, grain, oilseeds, fertilizers and a few other bulk products) and general cargo (everything else). Each class has its own shipping cost per tonne-mile, its own value per tonne, and a share of tonnes that fits the Neopanamax locks: only that share of each pair's trade may use the Panama Canal. Results are reported by class (energy = liquid bulk).

Trade between neighbours (shared land border), inside the EU and inside the Eurasian Economic Union is dropped as mostly land/pipeline trade (`land_pairs` in config.yaml), except India–China and China–Pakistan, which trade port to port. Tolls are treated as transfers: every solution reports shipper cost (with tolls), real resource cost (without tolls) and toll revenue for Egypt (Suez) and Panama. Outputs: [outputs/tables/baseline_fit.csv](outputs/tables/baseline_fit.csv), [outputs/tables/baseline_flows_by_class.csv](outputs/tables/baseline_flows_by_class.csv), [outputs/tables/baseline_costs_by_class.csv](outputs/tables/baseline_costs_by_class.csv), [outputs/figures/baseline_fit.png](outputs/figures/baseline_fit.png).

Model chokepoints are compared with PortWatch. searoute's `sunda` is compared with Sunda + Lombok combined. `chili` is labelled "Cape Horn / Magellan (searoute chili)" and is reporting only.

Cost parameters and their sources are in [config.yaml](config.yaml) (`costs`). Each canal's toll per tonne is its official toll revenue divided by its official cargo tonnage. The shipping costs per tonne-mile are 2023 freight-rate snapshots: single days that could not be checked against the original pages. The Panama-eligible shares have no public source. Both are `ASSUMPTION` and are varied in the sensitivity analysis (SPEC §4.8).

## Limitations

The full list is in [SPEC.md §8](SPEC.md). Recorded so far:

- **Panama and ship size:** the largest ships (Capesize bulk carriers, VLCC tankers, ultra-large container vessels) cannot use the Panama Canal. Since the commodity classes, only a fixed share of each class may use Panama, but these shares are assumptions.
- **Europe ↔ US West Coast:** the US coast weights are the same for every trading partner, so part of Europe–US trade starts or ends on the US West Coast and crosses Panama (80 Mt per year at baseline). In reality most of it uses Atlantic and Gulf ports.
- **Cape Horn / Magellan:** searoute's `chili` passage stands for both the Magellan Strait and Cape Horn, while PortWatch counts only the Magellan Strait, so modeled and observed tonnes are not comparable (reporting only).
- **One toll per canal:** each canal charges one average toll per tonne, while real tolls depend on ship type, size and load.
- **Australia at Sydney:** all Australian trade starts and ends at Sydney (region OCE), although most bulk exports (iron ore, LNG) leave from north-west Australia. Sea distances for Australian trade are therefore off.
- **Russia → China by sea:** all Russia → China trade is dropped as land trade (shared border), but part of it is seaborne (e.g. crude oil from western Russian ports via Suez and Malacca).

## Data sources

- Chokepoint transits (data as of 2026-11-29) and port volumes: Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org).
- Bilateral trade: CEPII BACI, Gaulier, G. and Zignago, S. (2010), "BACI: International Trade Database at the Product-Level. The 1994-2007 Version", CEPII Working Paper 2010-23. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37
- Land borders: CEPII Gravity database (release V202211, variable `contig`), Conte, M., Cotterlaz, P. and Mayer, T. (2022), "The CEPII Gravity database", CEPII Working Paper 2022-05. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=8
- Sea routes: searoute (Python package, version 1.6.2), https://github.com/genthalili/searoute-py
- Canal tolls and cargo: Suez Canal Authority, 2022 transit revenue and cargo (as reported by Hellenic Shipping News, Jan 2023); Panama Canal Authority, FY2023 traffic statistics, https://pancanal.com/wp-content/uploads/2023/11/01-Panama-Canal-Traffic.pdf. Neopanamax lock limits: Panama Canal Authority, https://pancanal.com/en/?p=11957
- Freight rates (2023 snapshots, see `config.yaml`): Argus Media (Capesize C5/C3, VLCC Ras Tanura–Ningbo), S&P Global Platts (C3, TD3C), Drewry World Container Index (Shanghai–Rotterdam). Container payload per TEU: Eurostat tables mar_mg_am_cwhc and mar_mg_am_cvh. Barrels per tonne of crude: Energy Institute, Statistical Review of World Energy.
- GDP: World Bank, World Development Indicators, NY.GDP.MKTP.CD (GDP, current US$). https://data.worldbank.org/indicator/NY.GDP.MKTP.CD
- GDP of Taiwan: International Monetary Fund, World Economic Outlook, October 2026, NGDPD (GDP, current prices, billions of US$). https://www.imf.org/external/datamapper/NGDPD
