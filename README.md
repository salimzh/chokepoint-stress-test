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
python src/download_portwatch.py   # IMF PortWatch chokepoints -> data/processed/chokepoints_daily.csv
python src/download_baci.py        # CEPII BACI trade (HS22, release V202601, year 2024) -> data/raw/baci/
python src/download_gdp.py         # World Bank GDP -> data/processed/gdp.csv
```

**PortWatch data as of 2026-11-29.** The project uses one frozen PortWatch snapshot (downloaded 2026-12-05, last day 2026-11-29; `portwatch.data_as_of` in [config.yaml](config.yaml)). It is not re-downloaded.

GDP is each country's latest available World Bank value; its year is in `gdp_year`, and values older than 2023 are flagged `stale`.

Field names and units: [docs/data_dictionary.md](docs/data_dictionary.md).

## Phase 2 — regions and candidate routes

```bash
python src/regions.py               # country -> region mapping -> data/processed/country_to_region.csv
python src/routes.py --checks-only  # route sanity checks only (SPEC §2.1)
python src/routes.py                # checks, all candidate routes -> data/processed/routes.csv, map -> outputs/figures/route_check.png
```

Regions and country assignments: [regions.yaml](regions.yaml). Split weights for multi-coast countries: `country_splits` in [config.yaml](config.yaml) (placeholders, ASSUMPTION).

## Data sources

- Chokepoint transits (data as of 2026-11-29): Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org).
- Bilateral trade: CEPII BACI, Gaulier, G. and Zignago, S. (2010), "BACI: International Trade Database at the Product-Level. The 1994-2007 Version", CEPII Working Paper 2010-23. https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37
- Sea routes: searoute (Python package, version 1.6.2), https://github.com/genthalili/searoute-py
- GDP: World Bank, World Development Indicators, NY.GDP.MKTP.CD (GDP, current US$). https://data.worldbank.org/indicator/NY.GDP.MKTP.CD
