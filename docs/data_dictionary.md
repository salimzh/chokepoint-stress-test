# Data dictionary

Every field name below was **read from the real data** (server metadata or the files themselves), not assumed.
Downloads were made on 2026-12-05. Raw files are in `data/raw/` (not in git); clean files are in `data/processed/`.

---

## 1. IMF PortWatch — chokepoints

Citation (required): **"Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org)."**
Licence: https://www.imf.org/external/terms.htm

### 1.1 Chokepoint list — `PortWatch_chokepoints_database`

- Server: `https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_chokepoints_database/FeatureServer/0`
- Official description: https://www.arcgis.com/home/item.html?id=fa9a5800b0ee4855af8b2944ab1e07af
- Raw: `data/raw/portwatch/chokepoints_layer.json` (field list), `chokepoints_count.json`, `chokepoints_page_000000.json`
- Clean: `data/processed/chokepoints.csv` (one row per chokepoint, sorted by number; `ObjectId` dropped)

| Field | Type (ArcGIS) | Meaning (from the official description) |
|---|---|---|
| `portid` | String | Chokepoint unique id, `chokepoint1` … `chokepoint28` |
| `portname` | String | Chokepoint name |
| `country` | String | Country the chokepoint is assigned to |
| `ISO3` | String | ISO3 code of that country |
| `continent` | String | Continent |
| `fullname` | String | Long name |
| `lat`, `lon` | Double | Location of the chokepoint (degrees) |
| `vessel_count_total` | Double | Yearly average number of ships transiting, AIS 2019–2024 (sum of the 5 types below) |
| `vessel_count_container` | Double | Same, container ships |
| `vessel_count_dry_bulk` | Double | Same, dry bulk carriers |
| `vessel_count_general_cargo` | Double | Same, general cargo ships |
| `vessel_count_RoRo` | Double | Same, ro-ro ships |
| `vessel_count_tanker` | Double | Same, tankers |
| `industry_top1`…`industry_top3` | String | Dominant traded industries by estimated volume (not official statistics) |
| `share_country_maritime_import` | Double | Not described in the official text (name suggests: share of country maritime imports) — **not used** |
| `share_country_maritime_export` | Double | Not described in the official text — **not used** |
| `LOCODE` | String | Not described in the official text (UN/LOCODE-style code) — **not used** |
| `pageid` | String | PortWatch web page id — not used |
| `countrynoaccents` | String | `country` without accents — not used |
| `ObjectId` | OID | Server row id (used only to order pages; dropped in clean file) |

### 1.2 Daily transits — `Daily_Chokepoints_Data`

- Server: `https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0` (a table, no geometry)
- Official description: https://www.arcgis.com/home/item.html?id=3da2b9ca97684916b75c4013f95d18ab
- Method paper: Arslanalp, Koepke & Verschuur (2021), *Tracking Trade from Space: An Application to Pacific Island Countries*, IMF WP/21/225.
- Raw: `data/raw/portwatch/daily_layer.json`, `daily_count.json`, `daily_page_000000.json` … (1000 rows per page, ordered by `ObjectId`)
- Clean: `data/processed/chokepoints_daily.csv` — one row per (`portid`, `date`), sorted; `ObjectId` dropped; checked: no duplicate (portid, date).

| Field | Type (ArcGIS) | Unit | Meaning (from the official description) |
|---|---|---|---|
| `date` | DateOnly (`YYYY-MM-DD` text) | day, UTC | Transit date |
| `year`, `month`, `day` | Integer | | Parts of `date` |
| `portid` | String | | Chokepoint id (joins to the chokepoint list) |
| `portname` | String | | Chokepoint name |
| `n_container`, `n_dry_bulk`, `n_general_cargo`, `n_roro`, `n_tanker` | Integer | ships/day | Transit calls by ship type. A transit spanning several days counts once; the same ship is not counted again within 48 h |
| `n_cargo` | Integer | ships/day | `n_container + n_dry_bulk + n_general_cargo + n_roro` (excludes tankers) |
| `n_total` | Integer | ships/day | `n_cargo + n_tanker` |
| `capacity_container`, `capacity_dry_bulk`, `capacity_general_cargo`, `capacity_roro`, `capacity_tanker` | Integer | metric tons/day | **Estimated trade volume carried** by transiting ships of that type: estimated payload share × deadweight tonnage, summed over ships |
| `capacity_cargo` | Integer | metric tons/day | Sum of the four non-tanker `capacity_*` fields |
| `capacity` | Integer | metric tons/day | Total estimated trade volume (all five types). **This is the field we use for chokepoint tonnage.** |
| `ObjectId` | OID | | Server row id (dropped in clean file) |

Note: despite its name, `capacity` is the estimated **cargo carried** (tonnes of goods), not the maximum the chokepoint can handle.

**Observed (download of 2026-12-05; this is the frozen project snapshot, "data as of 2026-11-29"):**
- 80,920 rows = 28 chokepoints × 2,890 days, 2019-01-01 → 2026-11-29. Every chokepoint has every day (no gaps).
- No missing values, no negative values. `year/month/day` agree with `date`.
- `n_total` = sum of the five `n_*` types exactly. `capacity` = sum of the five `capacity_*` types within rounding (max difference 4 t).
- The server's row count (`daily_count.json`) equals the number of rows downloaded; the script stops if they differ.
- Chokepoint names, from `chokepoint1` to `chokepoint28`: Suez Canal, Panama Canal, Bosporus Strait, Bab el-Mandeb Strait, Malacca Strait, Strait of Hormuz, Cape of Good Hope, Gibraltar Strait, Dover Strait, Oresund Strait, Taiwan Strait, Korea Strait, Tsugaru Strait, Luzon Strait, Lombok Strait, Ombai Strait, Bohai Strait, Torres Strait, Sunda Strait, Makassar Strait, Magellan Strait, Yucatan Channel, Windward Passage, Mona Passage, Balabac Strait, Bering Strait, Mindoro Strait, Kerch Strait.

### 1.3 Ports — `PortWatch_ports_database` (used for the split weights, Phase 2.2)

- Server: `https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/PortWatch_ports_database/FeatureServer/0`
- Official description: https://www.arcgis.com/home/item.html?id=acc668d199d1472abaaf2467133d4ca4
- Raw: `data/raw/portwatch/ports_layer.json`, `ports_count.json`, `ports_page_*.json`
- Clean: `data/processed/ports.csv` — 2,071 ports, sorted by `ISO3`, `portid`; `ObjectId` dropped.
- Fields: the same as the chokepoint list (§1.1), with `portid` = `port1`, `port2`, … The project uses only `portid`, `portname`, `ISO3`, `lat`, `lon`.

### 1.4 Port volumes — `Daily_Ports_Data` (used for the split weights, Phase 2.2)

- Server: `https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Ports_Data/FeatureServer/0` (one row per port and day; fields `import`, `export` in metric tons/day)
- Official description: https://www.arcgis.com/home/item.html?id=83b1bbc7b3354c5fb1f40673bb8f852e
- We do not download the daily rows. For each split country (`config.yaml` → `country_splits`) the **server** adds up one year (`portwatch.port_volume_year` = 2024, the BACI year) per port, with an ArcGIS statistics query (`outStatistics`, grouped by `portid, portname, ISO3`).
- Raw: `data/raw/portwatch/port_volumes_2024_<ISO3>.json` (9 files)
- Clean: `data/processed/port_volumes.csv`

| Column | Unit | Meaning |
|---|---|---|
| `iso3`, `portid`, `portname` | | Port (joins to `ports.csv` on `portid`) |
| `year` | | 2024 |
| `import_t`, `export_t` | metric tons/year | Sum of the daily `import` / `export` estimates over the year |
| `days` | days | Number of daily rows added up |

**Observed:** 459 ports in the 9 split countries (ARE 15, CAN 44, CHN 117, FRA 32, IND 37, MEX 30, RUS 48, SAU 18, USA 118); every port has all 366 days of 2024; 14 ports have zero tonnes in both directions (dropped from the weights).

---

## 2. CEPII BACI — bilateral trade

- Page: https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37
- File: `data/raw/baci/BACI_HS22_V202601.zip` (release V202601, HS 2022 nomenclature, years 2022–2024). Read directly from the zip.
- Year used: 2024 (most recent in the release).
- Citation: Gaulier, G. and Zignago, S. (2010), BACI: International Trade Database at the Product-Level, CEPII WP 2010-23.
- Files in the zip: `BACI_HS22_Y2022_V202601.csv`, `BACI_HS22_Y2023_V202601.csv`, `BACI_HS22_Y2024_V202601.csv`, `product_codes_HS22_V202601.csv`, `country_codes_V202601.csv`, `Readme.txt`.

### 2.1 Trade file — `BACI_HS22_Y2024_V202601.csv`

Units from the zip's `Readme.txt`: "Values in thousand USD and quantities in metric tons."

| Column | Read as | Unit | Meaning |
|---|---|---|---|
| `t` | integer | year | Year (all rows = 2024) |
| `i` | integer | | Exporter, BACI numeric country code (join to `country_code`) |
| `j` | integer | | Importer, BACI numeric country code |
| `k` | text | | HS 2022 6-digit product code (text, so leading zeros are kept: `080810`) |
| `v` | float | thousand USD | Trade value (FOB). USD = `v × 1000` |
| `q` | float | metric tons | Quantity. **Missing = empty field** (e.g. `2024,4,31,902710,0.032,`) |

**Observed:** 11,250,411 rows; 226 exporters, 226 importers, 5,606 HS6 products.
World total value 22.94 trillion USD; world total quantity 14.71 billion t (rows with `q` only).
Rows with missing `q`: 364,215 = 3.24% of rows, 1.31% of value (imputed in Phase 3, SPEC §3.1).

### 2.2 Country codes — `country_codes_V202601.csv`

| Column | Meaning |
|---|---|
| `country_code` | BACI numeric code (= `i`, `j` in the trade file) |
| `country_name` | Name |
| `country_iso2` | ISO2. Read with `keep_default_na=False` so text "NA" is not lost. Namibia's ISO2 is blank in the raw file (`516,Namibia,,NAM`) |
| `country_iso3` | ISO3 (no blanks; 238 rows). **This is the key we join on.** |

Some `country_name` values are double-encoded in the raw file (e.g. `CÃ´te d'Ivoire`, `TÃ¼rkiye`). We never use names for joining, only `country_iso3`.
BACI code 490 `S19` "Other Asia, nes" is Taiwan (no World Bank GDP; its GDP comes from the IMF WEO, §3).

---

## 3. World Bank — GDP

- Indicator: `NY.GDP.MKTP.CD`, GDP (current US$). https://data.worldbank.org/indicator/NY.GDP.MKTP.CD
- API: `https://api.worldbank.org/v2/country/all/indicator/NY.GDP.MKTP.CD?format=json&date=1960:2026`
- Raw: `data/raw/gdp/countries_page1.json`, `data/raw/gdp/NY.GDP.MKTP.CD_1960-2026_page1.json`
- Clean: `data/processed/gdp.csv` — **each country's latest available value** (human decision, Checkpoint 1, option b)

Raw API row fields used: `countryiso3code` (ISO3), `date` (year, text), `value` (USD, may be null). Country list fields used: `id` (ISO3), `name`, `region.id` (`"NA"` marks an aggregate such as "World" or "High income"; these are removed).

| Column (`gdp.csv`) | Unit | Meaning |
|---|---|---|
| `iso3` | | World Bank ISO3 code (World Bank uses a few non-ISO codes, e.g. `XKX` Kosovo, `CHI` Channel Islands) |
| `country` | | World Bank country name |
| `gdp_year` | | Year of this country's value = its latest year with data (differs between countries) |
| `gdp_usd` | current USD | GDP in `gdp_year` |
| `stale` | True/False | True when `gdp_year < 2023` (`gdp.stale_before_year` in config). **Must be carried into every output that uses GDP.** |
| `source` | | `World Bank WDI (NY.GDP.MKTP.CD)` or, for economies the World Bank does not cover, `IMF WEO October 2026 (NGDPD, code …)` |

**IMF World Economic Outlook (Taiwan only).** Human decision at Checkpoint 2: Taiwan (BACI `S19`) gets its GDP from the IMF WEO, October 2026 edition, indicator NGDPD (GDP, current prices, billions of US$; × 10⁹ in `gdp.csv`), IMF code `TWN`, year 2025.
API: `https://www.imf.org/external/datamapper/api/v1/NGDPD/TWN`; raw: `data/raw/gdp/imf_weo_NGDPD_TWN.json`. Value: 920.6 billion USD (2025). Settings: `config.yaml` → `gdp.imf_weo`.

**Observed (data last updated by the World Bank 2026-11-11):** 217 economies after removing aggregates; 214 have a World Bank value; with Taiwan, `gdp.csv` has 215 rows.
- `gdp_year` = 2025: 187 countries (incl. Taiwan); 2024: 14 (incl. ARE, LBN, AFG); 2023: 4.
- Stale (10): ASM (2022), CUB (2020), ERI (2011), GUM (2022), MAF (2021), MNP (2022), SSD (2015), SYR (2022), VIR (2022), YEM (2018).
- No value in any year (3, not in `gdp.csv`): GIB Gibraltar, PRK North Korea, VGB British Virgin Islands.

---

## 3b. CEPII Gravity — land borders (Phase 3.1)

- Page: https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=8 ; release V202211 (latest on 2026-12-05)
- Citation: Conte, M., Cotterlaz, P. and Mayer, T. (2022), "The CEPII Gravity database", CEPII Working Paper 2022-05.
- Raw: `data/raw/gravity/Gravity_csv_V202211.zip` (207 MB; inside: `Gravity_V202211.csv`, 1.25 GB, years 1948–2021, one row per (year, origin, destination)).
- Columns read: `year`, `iso3_o`, `iso3_d`, `country_exists_o`, `country_exists_d`, `contig` (1 = the two countries share a land border), `eu_o` (1 = origin is an EU member that year).
- Used: year 2021 (the last year), pairs where both countries exist. Gravity's `TWN` = BACI's `S19`. BACI countries not in Gravity 2021: `ATF`, `BLM` (islands: no land border). `contig` is known for every existing pair. Gravity's EU members in 2021 equal the EU27 list in `config.yaml` (checked by the script).

### `data/processed/contig_pairs.csv` (made by `src/download_gravity.py`)
Country pairs with `contig` = 1 in 2021, both directions (650 rows = 325 borders). Columns `iso3_o`, `iso3_d` (BACI ISO3 codes).

---

## 4. Other clean files

### `data/processed/chokepoints.csv`
The PortWatch chokepoint list (§1.1), one row per chokepoint, same columns as the server minus `ObjectId`.

### `data/processed/country_to_region.csv` (Phase 2.2, made by `src/regions.py`)
One row per (country, region). Covers all 226 countries that trade in BACI 2024 (238 rows, because split countries have several rows).

| Column | Meaning |
|---|---|
| `iso3` | BACI `country_iso3` |
| `region` | Region code from `regions.yaml` |
| `weight_export` | Share of the country's EXPORTS that leave from this region; a country's export weights add up to 1. 1.0 for most countries. The 9 split countries (`config.yaml` → `country_splits`) have one row per region, with weight = the region's share of the country's 2024 PortWatch port **export** tonnes (see `split_ports.csv`) |
| `weight_import` | The same for IMPORTS, from the ports' 2024 **import** tonnes |
| `landlocked` | True if the country has no seaport of its own (region = gateway region) |
| `note` | Gateway explanation, special case, or "split" (from `regions.yaml` → `landlocked`, `notes`) |

### `data/processed/split_ports.csv` (Phase 2.2, made by `src/regions.py`)
One row per port of a split country with non-zero 2024 tonnes (445 ports). It shows how each split weight was measured.

| Column | Unit | Meaning |
|---|---|---|
| `iso3` … `days` | | As in `port_volumes.csv` (§1.4) |
| `lat`, `lon` | degrees | Port location from `ports.csv` |
| `volume_t` | metric tons/year | `import_t + export_t` |
| `region` | | Candidate region (from `country_splits`) whose port is closest **by sea** (searoute distance, Northwest Passage closed) |
| `sea_nm` | nautical miles | Sea distance to that region's port |
| `sea_nm_to_candidates` | | Sea distances to every candidate region, for checking |

Export weight of (country, region) = Σ `export_t` of the country's ports in the region / Σ `export_t` of all its ports; import weight: the same with `import_t`.

### `data/processed/routes.csv` (Phase 2.3, made by `src/routes.py`)
Candidate sea routes for every ordered pair of the 28 regions (756 pairs, 2,266 routes, 1–6 per pair). Made with searoute 1.6.2 (Northwest Passage always closed), see SPEC §2.3 for the restriction search. Asia–Europe pairs also get the Cape of Good Hope route through Malacca (`config.yaml` → `routing.cape_via_malacca`); all 70 Asia–Europe pairs have one.

| Column | Unit | Meaning |
|---|---|---|
| `o`, `d` | | Origin and destination region codes |
| `route_id` | | 0, 1, 2, … in order of length; `route_id` 0 is the shortest route of the pair |
| `length_nm` | nautical miles | Route length (searoute, `units="naut"`) |
| `passages` | | searoute passage names crossed, sorted alphabetically, `;`-separated; empty = no passage. Names: `babalmandab, bosporus, chili, dardanelles, gibraltar, malacca, ormuz, panama, south_africa, sunda` (also possible in searoute but never used here: `bering, don-volga, northwest`). Mapping to PortWatch ids: `config.yaml` → `chokepoints.passage_to_portwatch`. `chili` (Strait of Magellan and Cape Horn) is mapped to PortWatch Magellan Strait (`chokepoint21`) for reporting only; it has no capacity in the model, nor does `dardanelles` |
| `sail_days` | days | `length_nm / (speed_knots × 24)`, speed from `config.yaml` → `routing.speed_knots` |

Region port CARIB (Colón) was moved from SPEC's 9.36 N, 79.90 W to 9.50 N, 79.95 W: the original point snapped to a network node inside the Panama Canal (see `regions.yaml`).

### `data/processed/pipeline_routes.csv` (Phase 4b, SPEC §3.8, made by `src/pipelines.py`)
Routes that use a bypass pipeline: sea leg → pipeline (or two pipelines in a row) → sea leg. For inspection only: `src/model.py` builds the same routes itself from `routes.csv` and `config.yaml` → `pipelines`. 2,567 routes: `sumed` 2,274, `eastwest` 104, `abu_dhabi` 69, `goreh_jask` 69, `eastwest+sumed` 51. Only crude oil (HS 2709, demand column `crude`) may use them (since Checkpoint 4b; liquid bulk before).

| Column | Unit | Meaning |
|---|---|---|
| `o`, `d` | | Origin and destination region |
| `route_id` | | 100, 101, … (sea routes use 0, 1, 2, …) |
| `length_nm` | nautical miles | Length of the sea legs only (the pipeline itself is not counted) |
| `passages` | | Chokepoints crossed by the sea legs, plus the pipeline capacity group(s) (`pipeline_saudi_uae`, `pipeline_goreh_jask`, `pipeline_sumed`), sorted, `;`-separated. Never contains the chokepoint the pipeline bypasses |
| `sail_days` | days | Sailing days of the sea legs (time in the pipeline is not counted) |
| `pipeline` | | Pipelines used, joined with `+`, e.g. `eastwest+sumed` |

For the same pair, pipelines and chokepoints crossed, only the shortest combination of sea legs is kept.

### `data/processed/demand.csv` (Phase 3.1, made by `src/demand.py`)
Annual sea trade between region pairs by commodity class and energy flag, from BACI 2024 (HS22 V202601). One row per (o, d, class, energy, crude): 4,180 rows over 1,066 region pairs. Since Phase 4c, `o` and `d` can also be an inland node (INL_KAZ, INL_UZB, INL_KGZ, INL_TJK, INL_TKM, INL_ARM; 821 rows, 112.1 Mt before s), and pairs between two inland nodes are dropped (3.12 Mt). Before anything else, BACI quantity outliers are fixed (`config.yaml` → `quantity_cleaning`: flows of at least 1 Mt priced below 0.2 × the tonne-weighted HS6 median of the other flows get q = value / median; 21 flows, 213.2 → 31.2 Mt). Missing BACI quantities are imputed with the median value per tonne of the same HS2 chapter. Electricity (HS 2716) and precious stones, precious metals and jewellery (HS 71, travel by air) are dropped (`config.yaml` → `not_seaborne`). Pairs dropped as land trade: `config.yaml` → `land_pairs` (land border, both in the EU, both in the EAEU, both in continental Europe = the EU plus Moldova, Belarus, the Western Balkans, Switzerland and Norway; Ukraine was removed from this list after the Checkpoint 4b follow-ups). Kept: 10.14 billion t, 13.96 trillion USD. Exporters' trade is shared over regions with `weight_export`, importers' with `weight_import`. Pairs inside one region are dropped. **Not yet multiplied by the scale factor s** (the model does that).

| Column | Unit | Meaning |
|---|---|---|
| `o`, `d` | | Origin and destination region |
| `class` | | `liquid_bulk`, `dry_bulk` or `general` (SPEC §3.6): longest matching HS prefix in `config.yaml` → `commodity_classes`; no match = `general` |
| `energy` | True/False | Reporting flag (SPEC §3.1): HS 27 except electricity (`config.yaml` → `energy_reporting`), including coal and petroleum coke whatever their class |
| `crude` | True/False | Crude oil, HS 2709 (`config.yaml` → `crude_oil`): the only cargo allowed in the bypass pipelines (SPEC §3.8) and in the Central Asian oil pipelines (Phase 4c). 477 rows, 1.75 billion t |
| `tonnes` | metric tons/year | d_k, BACI tonnes (cleaned and imputed q included) |
| `value_usd` | USD/year | V_k, BACI value (FOB) |
| `value_per_tonne_usd` | USD/t | V_k / d_k |

### `data/processed/demand_countries.csv` (Phase 3.1, made by `src/demand.py`)
The same demand before summing over countries: 61,942 rows (o, d, class, energy, crude, exporter, importer). Summed over `iso3_o` and `iso3_d` it gives `demand.csv`. Used to share cost changes out to countries (SPEC §4.6) and for the Europe–US sensitivity run (§4.8).

| Column | Unit | Meaning |
|---|---|---|
| `o`, `d`, `class`, `energy` | | As in `demand.csv` |
| `iso3_o`, `iso3_d` | | Exporter and importer country (ISO3) |
| `tonnes` | metric tons/year | The country pair's tonnes in this region pair (after the region weights) |
| `value_usd` | USD/year | The same for value |

### `outputs/tables/baseline_fit.csv` (Phase 3, made by `src/model.py`)
One row per chokepoint mapped to PortWatch, then one row per passage group (`config.yaml` → `passage_groups`; `se_asian_straits` = Malacca + Sunda + Lombok, modeled = `malacca` + `sunda` flows): `passage` (searoute name or group name), `kind` (capacitated / validation only / reporting only / group), `portid` (PortWatch id; several ids joined with `+` are summed, e.g. `sunda` = Sunda + Lombok `chokepoint19+chokepoint15`), `label` (name used in tables and figures: the PortWatch name, or `config.yaml` → `chokepoints.labels`), `observed_Mt` (PortWatch mean daily `capacity` 2019-01-01…2023-10-31 × 365, million t/year, summed over the ids), `modeled_Mt` (baseline LP flow, million t/year), `modeled_over_observed`, `capacity_Mt` (99th percentile of daily tonnes × 365; capacitated only), `utilisation` (modeled / capacity), `shadow_price_usd_per_t` (USD per extra tonne of annual capacity), `observed_2024_Mt` and `modeled_over_observed_2024` (second reference, `config.yaml` → `fit_second_reference`: observed 2024 tonnes, Bosporus only; empty for the other rows).

### `outputs/tables/baseline_flows_by_class.csv` (Phase 3, SPEC §3.6, made by `src/model.py`)
One row per chokepoint (same `passage` names), then one per pipeline capacity group (`pipeline_saudi_uae`, `pipeline_goreh_jask`, `pipeline_sumed`): baseline LP tonnes per year through it, in million t, for `liquid_bulk`, `dry_bulk`, `general` and `total`; the same tonnes split by the energy flag (`energy`, `non_energy`); `energy_share` = energy / total.

### `outputs/tables/baseline_costs_by_class.csv` (Phase 3, SPEC §3.6, made by `src/model.py`)
One row (`group`) per class, then `total`, then `energy` and `non_energy` (the same tonnes split by the energy flag): `demand_Mt` (scaled demand, million t/year), `unserved_Mt`, `unserved_value_bn`, `shipper_cost_bn` (incl. tolls), `real_cost_bn` (excl. tolls; Panama friction included), `tolls_bn` (toll revenue, all canals), `lost_trade_bn` (penalty for unserved tonnes); money in billion USD/year.

### `outputs/tables/baseline_pipelines.csv` (SPEC §3.8, made by `src/model.py`)
One row per pipeline capacity group: `group` (`pipeline_saudi_uae`, `pipeline_goreh_jask`, `pipeline_sumed`), `pipelines` (the links in the group), `capacity_Mt` (EIA total capacity, not spare, million t/year), `baseline_Mt` (crude oil the baseline LP sends through it), `spare_Mt` (= capacity − baseline use), `utilisation` (baseline / capacity), `shadow_price_usd_per_t`.

### `outputs/tables/calibration.csv` (Phase 3, SPEC §3.4 and §3.7, made by `src/model.py`)
One row. The only numbers fitted to data, both on the pre-crisis baseline (in-sample): `s` (scale factor), `modeled_Mt` and `observed_Mt` (unscaled modeled and observed tonnes through Malacca + Suez + Panama, no chokepoint capacity limits; pipeline capacities and, since Phase 4c, the Central Asian gateway capacities are kept, so s is found by fixed-point iteration), `panama_friction_usd_per_t` (f), `panama_flow_Mt` (baseline Panama flow with f) and `panama_target_Mt` (observed PortWatch Panama flow).

### `data/processed/gateway_land_legs.csv` (Phase 4c, made by `src/gateways.py`)
For inspection only: `src/model.py` computes the same land legs itself from `config.yaml` → `central_asia`. One row per (inland node, gateway link, class) that may be used (pipeline links: liquid bulk only; the model then keeps only crude oil on them). 99 rows.

| Column | Unit | Meaning |
|---|---|---|
| `node`, `iso3` | | Inland node (e.g. `INL_KAZ`) and its country |
| `link` | | Gateway link of `config.yaml` → `central_asia.links` (e.g. `mc_poti`, `cpc`) |
| `label` | | Gateway label of the gateways doc (e.g. `G_MC_POTI`); Atyrau–Samara shares `G_RU_BALTIC` with the Russian rail to the Baltic |
| `mode` | | `rail` or `pipeline` |
| `class` | | Commodity class |
| `origin` | | Representative origin (`KAZ_west` = Atyrau for liquid bulk, `KAZ_centre` = Karaganda otherwise; other countries: their capital) |
| `port`, `region` | | Gateway port and the model region whose sea routes follow |
| `group` | | Capacity row (`gw_...`; empty = no limit, Armenia → Poti) |
| `km`, `km_source` | km | Land distance and where it comes from (TITR or CPC distance, or great circle × circuity) |
| `days`, `days_source` | days | Days on the land leg, for the holding cost (since the Checkpoint 4c review): the TITR transit time where there is one, otherwise km / 261.2 km per day; pipelines 0 |
| `usd_per_tkm` | USD per t-km | Rail rate of the class, or the pipeline tariff |
| `handling_usd_per_t` | USD/t | Port handling (rail only) |
| `caspian_extra_usd_per_t` | USD/t | Extra cost of the Caspian crossing (Middle Corridor, BTC): rate × 389 km × (1/0.775 − 1) |
| `land_usd_per_t` | USD/t | Land cost = rate × km + handling + Caspian extra |

### `data/processed/gateway_routes.csv` (Phase 4c, made by `src/gateways.py`)
For inspection only: `src/model.py` builds the same routes itself. Every gateway route in the format of `routes.csv`, plus `link`: 6,260 routes over 336 (inland node, region) pairs. A route = land leg + a candidate sea route from the link's port region (empty sea leg when the partner is in that region). `route_id` starts at 200. `passages` = the sea route's passages + the gateway label + the capacity row (e.g. `G_MC_POTI;bosporus;gw_titr`). `length_nm` and `sail_days` count the sea leg only (the model adds the land days of `gateway_land_legs.csv` to the holding cost). Pipeline links appear only as exports.

## 5. Phase 4 outputs (made by `src/scenarios.py` and `src/sensitivity.py`)

Common definitions:
- Observed level in a window = mean daily PortWatch tonnes × 365. Observed % change = window level / reference level − 1, for two reference windows (`config.yaml` → `scenarios.reference_windows`): `pre_crisis` (2019-01-01…2023-10-31) and `jan_oct_2023` (2023-01-01…2023-10-31). Modeled % change = scenario flow / baseline flow − 1.
- `cap_method`: `relative` (primary; capped capacity = modeled baseline flow × (1 + observed % change vs `pre_crisis`)) or `absolute` (robustness check; capped capacity = observed level in the window).
- Passage groups (`se_asian_straits`) are rows like the passages: flows and observed tonnes are summed.
- Money columns are changes against the baseline, in billion USD/year:
  - `d_total_bn`: LP objective = shipper cost + lost trade.
  - `d_shipper_bn`: including tolls.
  - `d_real_bn`: excluding tolls, including Panama friction.
  - `d_lost_trade_bn`: the unserved-tonne penalty.
  - `d_social_bn`: `d_real_bn` + `d_lost_trade_bn`, the cost to the world (tolls are transfers).
  - `d_toll_suez_bn`, `d_toll_panama_bn`: toll revenue change of Egypt and of Panama.
- `unserved_Mt`, `unserved_value_bn`, `unserved_energy_Mt`, `unserved_energy_value_bn` are the scenario's levels, not changes.
- Parts columns (SPEC §4.3), bn USD/year: `rerouting_bn` (real cost of the trade still served − its baseline real cost per tonne × tonnes still served), `lost_trade_value_bn` (penalty × extra unserved tonnes), `saved_shipping_bn` (baseline real cost of the tonnes no longer shipped, negative), `net_lost_trade_bn` (= lost trade + saved shipping); `rerouting_bn` + `net_lost_trade_bn` = `d_social_bn`. `substitutability_index` = `net_lost_trade_bn` / `d_social_bn` (0 to 1; 0 = all rerouting, 1 = all lost trade; empty when the scenario raises the social cost by less than 1 million USD). `index_clipped`: True when the raw index was outside [−0.01, 1.01] and was clipped (a part is negative because the closure frees room on a row that binds at baseline; [model.md](model.md) §1). `classification`: `non-substitutable` if the index > 0.5, else `substitutable`. `borderline`: True when the index is within 5 percentage points of 0.5 (0.45 to 0.55), so the class could flip. Formulas: [model.md](model.md).

| File | Rows | Columns |
|---|---|---|
| `validation_redsea.csv` (§4.1) | cap method × (mapped passage, then group) | `cap_method`, `passage`, `capped_at_observed` (True when capped: the chokepoints listed in `config.yaml`, plus every capacitated one whose observed change exceeds ±20%, except Suez, the Cape and the Southeast Asian straits; in 2024: Bab-el-Mandeb and Panama), `observed_window_Mt` (2024), `observed_pre_crisis_Mt`, `observed_change_vs_pre_crisis_pct`, `observed_jan_oct_2023_Mt`, `observed_change_vs_jan_oct_2023_pct`, `modeled_base_Mt`, `modeled_scenario_Mt`, `modeled_change_pct`, `modeled_energy_change_pct`, `modeled_non_energy_change_pct`, `error_vs_pre_crisis_pp` and `error_vs_jan_oct_2023_pp` (modeled − observed % change, percentage points) |
| `validation_redsea_costs.csv` (§4.1) | one per cap method | `cap_method`, `scenario`, money, unserved and parts columns |
| `validation_2026.csv` (§4.2) | stage × cap method × passage | `stage` (`Hormuz`: 2026-03-02…07-19; `Hormuz + Bab-el-Mandeb`: 2026-07-20…11-29; Hormuz and Bab-el-Mandeb capped in both, the Bosporus in stage 2 by the ±20% rule), then as above |
| `validation_2026_costs.csv` (§4.2) | stage × cap method | `stage`, `cap_method`, money, unserved and parts columns |
| `closure_value.csv` (§4.3) | one per capacitated chokepoint | `scenario`, `rank` (1 = largest `d_total_bn`), money, unserved and parts columns (with `substitutability_index`, `classification` and `borderline`). Log rule (robustness note only): `baseline_flow_Mt` (baseline tonnes through the closed chokepoint(s)), `still_served_Mt` (of those, tonnes still shipped), `avg_shadow_price_usd_per_t` (`d_total_bn` / `baseline_flow_Mt`), `rerouting_premium_usd_per_t` (extra shipper cost of all served trade / `still_served_Mt`; empty when nothing is still served), `penalty_usd_per_t` (tonne-weighted penalty of the trade through it), `classification_log_rule` (`substitutable` if the average shadow price is closer, on a log scale, to the premium than to the penalty; otherwise `non-substitutable`) |
| `combined_scenarios.csv` (§4.5) | Hormuz + Bab-el-Mandeb, Suez + Panama, Malacca alone | as `closure_value.csv` |
| `value_curves.csv` (§4.4) | chokepoint × capacity share 1.0…0.0 | `chokepoint`, `capacity_share`, `capacity_Mt`, `flow_Mt`, `d_total_bn`, `shadow_price_usd_per_t` (slope of the curve), `unserved_Mt`, `substitutability_index` and `borderline` (of that step) |
| `value_curves_steepness.csv` (§4.4) | one per chokepoint | `binds_from_share` (largest capacity share with a shadow price > 0), `price_at_80`, `price_at_50`, `price_at_20` (shadow price, USD/t, at 80/50/20% of capacity), `closure_d_total_bn` |
| `incidence.csv` (§4.6) | scenario × country | `scenario` (closures and combined), `rank` (1 = largest cost / GDP), `iso3`, `country`, `provisional` (True for the countries in `config.yaml` → `incidence.provisional`; empty since the Checkpoint 4c review, so always False), `as_exporter_usd`, `as_importer_usd` (each pair's cost change shared 50/50, then by the country's BACI value share in the pair), `toll_loss_usd` (Suez → EGY, Panama → PAN), `total_usd`, `gdp_usd`, `cost_pct_gdp`. Summed over countries, `total_usd` = `d_social_bn` |
| `sensitivity.csv` (§4.8) | base run, then one per variant | `variant`, `parameter`, `setting`; re-fitted `s` and `friction_usd_per_t`; `panama_flow_Mt`, `base_total_bn`, `base_real_bn`, `base_unserved_Mt` (baseline of the run); `pipeline_flow_Mt` (baseline tonnes per pipeline capacity group, `group:Mt`); `binding_capacity` (capacity rows binding at baseline, chokepoints and pipeline groups, `name:shadow price`), `n_size_rows_binding` and `size_price_median` (Panama ship-size rows); `closure_<chokepoint>_bn` (Δ total cost of closing it, bn USD/yr); `index_<chokepoint>` (substitutability index of that closure); `class_<chokepoint>` (`substitutable` / `non-substitutable`: index > 0.5); `borderline_<chokepoint>` (index 0.45 to 0.55); `clipped_<chokepoint>` (index clipped to [0, 1], see `index_clipped`); `class_log_<chokepoint>` (log rule, robustness note); `ranking`; `moved_Mt_unscaled` (Europe–US runs: tonnes moved off US_W, before s); `seconds`; `spearman_rho` (rank correlation of the closure values with the base run); `same_ranking` |

## 6. Phase 4c outputs (made by `src/central_asia.py`)

Scenario labels: `S1 baseline`, `S2 Bosporus closed`, `S3 Russian rail restricted (dry bulk -97%)`, `S4 Hormuz closed`, `S5 Hormuz + Bab-el-Mandeb at observed 2026 levels + Russian rail restricted` (caps of validation B stage 2: relative method, ±20% rule, so the Bosporus too), `S5-full (Hormuz and Bab-el-Mandeb fully closed, Bosporus open) + Russian rail restricted` (called S5-worst until the Checkpoint 4d review), then `S6.1 policy + …` to `S6.5-full policy + …` (the same with the Middle Corridor at 10 Mt and Kazakh BTC at 7 Mt). Every change is against S1.

| File | Rows | Columns |
|---|---|---|
| `ca_gateway_validation.csv` (gateways doc §2.6) | one per observed 2025 gateway volume | `gateway`, `observed_2025_Mt`, `modeled_Mt` (baseline, scaled by s), `modeled_unscaled_Mt` (= modeled / s), `modeled_over_observed`, `capacity_Mt` and `shadow_price_usd_per_t` (of the gateway row, if the row is one), `rank_observed`, `rank_modeled` (among the 7 gateway rows), `row`, `note` |
| `ca_scenarios.csv` | one per scenario | money, unserved and parts columns of the world (as `closure_value.csv`, incl. `index_clipped`), `ir_bnd_Mt` and `ir_bnd_outside_gulf_Mt` (tonnes on the Iranian gateway, all and to or from regions outside the Gulf), `routes_outside_gulf`, `routes_outside_gulf_not_crossing_hormuz` (must be 0), `ca5_total_bn`, `ca5_total_pct_gdp` (Central Asia's five countries) |
| `ca_incidence.csv` | scenario × (KAZ, UZB, KGZ, TJK, TKM, ARM, CA5) | `rerouting_usd`, `lost_trade_usd`, `saved_shipping_usd`, `net_lost_trade_usd`, `total_usd` (each pair's parts with shipper costs, tolls included, shared 50/50 to exporter and importer by BACI value; `total_usd` = the country's `total_usd` in `incidence.csv`), `gdp_usd`, `rerouting_pct_gdp`, `net_lost_trade_pct_gdp`, `total_pct_gdp`, `unserved_Mt` and `unserved_value_usd` (change in the unserved tonnes, and their BACI value, of the country's own pairs), `provisional`. `CA5` = KAZ + UZB + KGZ + TJK + TKM |
| `ca_gateway_shadow_prices.csv` | scenario × gateway capacity row | `row` (`gw_cpc`, `gw_btc`, `gw_titr`, `gw_atyrau_samara`, `gw_ru_rail`, `gw_cn_lyg`, `gw_ir`; `gw_ru_rail_dry` in the restricted scenarios), `capacity_Mt`, `flow_Mt`, `utilisation`, `shadow_price_usd_per_t` |
| `ca_gateway_flows.csv` | scenario × node × link × direction | `dry_bulk`, `general`, `liquid_bulk`, `total` (Mt/yr), `label`, `group` |
| `ca_binding_gateway.csv` | scenario × country | `binding_gateway` (the gateway row with the largest tonnes × shadow price on the country's cheapest routes at shadow prices; `none` if no gateway row binds), `gateway_shadow_price_usd_per_t`, `gateway_tonnes_held_Mt` (tonnes whose cheapest route crosses it), `gateway_weight_bn` (tonnes × shadow price); the same for the largest non-gateway row (`binding_other`, …); `demand_Mt` (the country's scaled demand) |
| `ca_gateway_validation_s1.csv` | as `ca_gateway_validation.csv` | the same validation in the sensitivity run with s = 1 for every pair with an inland node (other pairs keep s); `modeled_Mt` is then in BACI tonnes for the inland nodes' trade, so there is no `modeled_unscaled_Mt` column |
| `ca_s5_caps.csv` | one per chokepoint capped in S5 | `scenario`, `chokepoint`, `baseline_flow_Mt` (S1), `capacity_Mt` (uncapped), `cap_Mt` (= S1 flow × observed 2026 level / pre-crisis level), `cap_vs_baseline_flow_pct` |
| `ca_sensitivity.csv` | variant × scenario | `parameter`, `setting`, `s` (re-fitted, Panama friction kept; the run "scale factor for INL_ pairs" uses s = 1 for every pair with an inland node and the central s for the others), `scenario`, `d_social_world_bn`, `unserved_world_Mt`, `ca5_total_bn`, `ca5_total_pct_gdp`, `<ISO3>_pct_gdp`, `price_<row>` (gateway shadow prices) |

## 7. Phase 4d outputs (made by `src/download_pinksheet.py` and `src/switching.py`)

### `data/raw/worldbank/CMO-Historical-Data-Monthly.xlsx`
World Bank Commodity Price Data (the Pink Sheet), monthly prices in nominal USD, "Updated on December 02, 2026". Sheet `Monthly Prices`: row 5 = series names (e.g. "Crude oil, Brent", "Crude oil, Dubai"), row 6 = units ("($/bbl)"), then one row per month (column A = `2024M01`, …).

### `data/processed/crude_spread_2024.csv`
One row per month of 2024: `month`, `brent_usd_bbl`, `dubai_usd_bbl`, `brent_minus_dubai`, `abs_spread` (USD/bbl), `delta_usd_per_t` (= `abs_spread` × 7.33 bbl/t). The switching premium δ = mean of `abs_spread` × 7.33 = 9.47 USD/t (`config.yaml` → `switching.delta_usd_per_t`).

### `outputs/tables/switching_*.csv`
Model S = supplier switching for crude oil (SPEC Phase 4d) with the ban on Russian crude imports and the calibrated pair terms (SPEC §4d.7, §4d.8); Model F = fixed bilateral demand (Phases 3–4c), the main model. **S0** = Model S with the ban but without the terms (reported for comparison). Tonnes are scaled by s; changes are against each model's own baseline. Columns with the prefix `F_` / `S0_` / `S_` belong to Model F / S0 / S.

Units: an exporter unit is a region, or `<region>:RUS` for Russia's crude; an importer unit is a region, or `<region>:ban` for the countries that ban Russian crude imports (EU27, GBR, USA, CAN).

| File | Rows | Columns |
|---|---|---|
| `switching_baseline_bilateral.csv` | crude exporter unit × importer unit with a route | `exporter`, `importer`, `banned` (Russian unit → banning unit: no e-copy), `B_Mt` (BACI baseline tonnes), `b_Mt` (baseline relationship, ≤ `B_Mt`), `e_Mt` (new or expanded, pays δ), `t_usd_per_t` (calibrated term), `model_s_Mt` (= b + e at the Model S baseline), `deviation_Mt` (= `model_s_Mt` − `B_Mt`), `s0_Mt`, `s0_deviation_Mt` (the same for S0) |
| `switching_baseline_check.csv` | model (S0, S) | `model`, `crude_Mt` (all crude), `moved_Mt` (half the sum of \|deviation\| = tonnes that changed supplier), `moved_share`, `largest_abs_deviation_Mt`, `e_flow_Mt`, `pairs_changed` (\|deviation\| > 0.01 Mt), `baseline_pairs`, `new_pairs_used`, `banned_Mt` (tonnes on banned pairs, all b-copies), `crude_unserved_Mt`, `total_cost_F_bn`, `total_cost_S_bn` (LP objectives at baseline) |
| `switching_baseline_flows.csv` | passage, group, gateway label or capacity row | `passage`, `model_F_Mt`, `model_S0_Mt`, `model_S_Mt` (baseline tonnes), `S0_vs_F_pct`, `S_vs_F_pct` |
| `switching_calibration.csv` | crude exporter unit × importer unit with a route | `exporter`, `importer`, `banned`, `c_other` / `c_panama` (cheapest route cost without / through Panama, with the Model F baseline shadow prices added, USD/t), `C_usd_per_t` (effective cost C_ij), `t_usd_per_t` (fitted term), `lambda_j` (importer price), `a_i` (exporter scarcity price), `m_ij` (value of the baseline relationship; empty for new pairs), `B_Mt` (docs/model.md §3.3) |
| `switching_calibration_summary.csv` | one | `unit_pairs`, `terms_nonzero` (\|t\| > 0.005), `nonzero_on_baseline_pairs`, `nonzero_on_new_pairs`, `baseline_Mt_with_nonzero_term`, `sum_abs_t`, `tonne_weighted_mean_abs_t_baseline`, `t_min`, `t_p10_nonzero`, `t_median_nonzero`, `t_p90_nonzero`, `t_max`, `pairs_from_1Mt` (pairs with B ≥ 1 Mt), `max_abs_t_pairs_from_1Mt`, `share_of_baseline_Mt_with_abs_t_over_5` |
| `switching_validation.csv` | validation window × compared passage | `validation` (A: Red Sea 2024; B: Hormuz 2026; B: Hormuz + Bab-el-Mandeb 2026), `passage`, `capped`, `observed_change_vs_pre_crisis_pct`, `observed_change_vs_jan_oct_2023_pct`, then per model `F_` / `S0_` / `S_`: `base_Mt`, `scenario_Mt`, `change_pct`, `energy_change_pct` (relative caps, as in validations A and B) |
| `switching_validation_fit.csv` | window × model | `validation`, `model`, `cap_method`, `n` (compared, uncapped passages), `mae_vs_<reference>_pp`, `same_sign_vs_<reference>` (as in Phase 4), `crude_unserved_Mt`, `unserved_Mt` |
| `switching_closures.csv` | closure or combined scenario | per model `F_` / `S_`: `d_total_bn`, `d_social_bn`, `rerouting_bn`, `net_lost_trade_bn`, `substitutability_index`, `index_clipped`, `classification`, `borderline`, `unserved_Mt`, `crude_unserved_Mt`; `S_minus_F_d_social_bn`, `class_changed` |
| `switching_sensitivity_baseline.csv` | Model S run (central; δ × 0; δ × 2; supply +5%; terms re-fitted in each run) | `parameter`, `setting`, `delta_usd_per_t`, `supply_headroom`, then the columns of `switching_baseline_check.csv` (without `model`) and of `switching_calibration_summary.csv` |
| `switching_sensitivity_validation.csv`, `switching_sensitivity_validation_fit.csv`, `switching_sensitivity_closures.csv` | run × … | as the files above (Model S columns only), plus `parameter`, `setting`, `delta_usd_per_t`, `supply_headroom` |


## 8. Phase 6 outputs (made by `src/paper_assets.py`; nothing is solved, only tables of §5–§7 are read)

| File | One row per | Columns |
|---|---|---|
| `outputs/tables/final_closures.csv` | closure or combined scenario (Malacca alone left out: the same as Malacca), largest Δ social first | `scenario`; Model F (main): `d_social_bn`, `rerouting_bn`, `net_lost_trade_bn`, `lost_trade_share` (substitutability index, 0–1), `classification`, `borderline`, `index_clipped`, `unserved_Mt` (all unserved tonnes in the scenario, including the 11.83 Mt unserved at baseline); Model S (robustness): `model_s_d_social_bn`, `model_s_lost_trade_share`, `model_s_classification`, `model_s_borderline` |
| `outputs/tables/final_validation.csv` | validation window × compared (uncapped) passage | `validation`, `passage`, `observed_vs_2019_23_pct`, `observed_vs_jan_oct_2023_pct`, `model_f_pct`, `model_s_pct` (% change in annual tonnes, relative caps) |

Figures (`outputs/figures/`):
- `closure_decomposition.png`: Δ social cost of every closure, split into rerouting and net lost trade (Model F), with the class; a diamond marks Model S's Δ social cost.
- `incidence_top.png`: the 12 countries with the highest cost as % of GDP, Hormuz closed and Bosporus closed (Model F).
- `model_s_validation.png`: validations A and B at the uncapped passages: observed (two references), Model F and Model S.
- `central_asia.png`: the cost to the five Central Asian countries (% of their GDP) in scenarios S2–S5-full, with today's gateways and with the 2027 policy capacities.
- `app.png`: screenshot of the Streamlit app (Phase 5), preset "Hormuz + Bab-el-Mandeb 2026".
