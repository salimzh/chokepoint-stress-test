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

**Observed (download of 2026-12-05):**
- 80,920 rows = 28 chokepoints × 2,890 days, 2019-01-01 → 2026-11-29. Every chokepoint has every day (no gaps).
- No missing values, no negative values. `year/month/day` agree with `date`.
- `n_total` = sum of the five `n_*` types exactly. `capacity` = sum of the five `capacity_*` types within rounding (max difference 4 t).
- The server's row count (`daily_count.json`) equals the number of rows downloaded; the script stops if they differ.
- Chokepoint names, from `chokepoint1` to `chokepoint28`: Suez Canal, Panama Canal, Bosporus Strait, Bab el-Mandeb Strait, Malacca Strait, Strait of Hormuz, Cape of Good Hope, Gibraltar Strait, Dover Strait, Oresund Strait, Taiwan Strait, Korea Strait, Tsugaru Strait, Luzon Strait, Lombok Strait, Ombai Strait, Bohai Strait, Torres Strait, Sunda Strait, Makassar Strait, Magellan Strait, Yucatan Channel, Windward Passage, Mona Passage, Balabac Strait, Bering Strait, Mindoro Strait, Kerch Strait.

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

---

## 3. World Bank — GDP

- Indicator: `NY.GDP.MKTP.CD`, GDP (current US$). https://data.worldbank.org/indicator/NY.GDP.MKTP.CD
- API: `https://api.worldbank.org/v2/country/all/indicator/NY.GDP.MKTP.CD?format=json&date=2015:2026`
- Raw: `data/raw/gdp/countries_page1.json`, `data/raw/gdp/NY.GDP.MKTP.CD_2015-2026_page1.json`
- Clean: `data/processed/gdp.csv`

Raw API row fields used: `countryiso3code` (ISO3), `date` (year, text), `value` (USD, may be null). Country list fields used: `id` (ISO3), `name`, `region.id` (`"NA"` marks an aggregate such as "World" or "High income"; these are removed).

| Column (`gdp.csv`) | Unit | Meaning |
|---|---|---|
| `iso3` | | World Bank ISO3 code (World Bank uses a few non-ISO codes, e.g. `XKX` Kosovo, `CHI` Channel Islands) |
| `country` | | World Bank country name |
| `year` | | Year of the value (all rows = latest year with data) |
| `gdp_usd` | current USD | GDP |

**Observed (data last updated by the World Bank 2026-11-11):** 217 economies after removing aggregates. Latest year with data = 2025: 186 countries, total 116.45 trillion USD.
31 economies have no 2025 value. Those with 2024 but not 2025 values: ABW, AFG, ARE, BHS, BMU, CUW, CYM, FRO, LBN, LIE, MCO, NCL, PYF, TCA. Older gaps: ASM, CHI, CUB (last 2020), ERI (none), GIB (none), GRL, GUM, IMN, MAF, MNP, PRK (none), SMR, SSD (last 2015), SYR (last 2022), VGB (none), VIR, YEM (last 2018).

---

## 4. Other clean files

### `data/processed/chokepoints.csv`
The PortWatch chokepoint list (§1.1), one row per chokepoint, same columns as the server minus `ObjectId`.
