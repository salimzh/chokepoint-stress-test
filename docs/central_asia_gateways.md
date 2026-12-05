# Phase 4c — Central Asia multi-gateway extension

Compiled 2026-12-05 for the chokepoint-stress-test project. Put this file in `docs/`.

## 1. Why this phase exists

In Phases 1–4, every landlocked Central Asian country (KAZ, UZB, KGZ, TJK, TKM) reaches the sea through **one** gateway, the Black Sea region (BLACK). A Bosporus closure therefore strands all of their overseas trade, and the model reports implausible losses (for example, Kyrgyzstan at 15% of GDP).

In reality, Central Asia reaches the sea through **five gateway systems**. Each one is now exposed to a real, documented disruption:

| Gateway | Port region in model | Recent disruption (sources in §3) |
|---|---|---|
| Russia → Black Sea (rail, CPC pipeline) | BLACK | CPC deliveries −24.8% y/y in Q1 2026 after attacks on infrastructure |
| Russia → Baltic (rail, Atyrau–Samara pipeline) | BALTIC | Kazakh coal transit to Europe through Russia −97% Aug→Oct 2026; grain to Estonian ports refused Oct 2026 |
| Middle Corridor (rail + Caspian ferry → Georgia / Türkiye; BTC pipeline) | BLACK (Poti/Batumi), MED_E (Ceyhan/Mersin) | Caspian Sea level fall: vessels loaded to only 75–80% |
| China → Lianyungang (rail) | CN_N | (capacity-limited, no major shock) |
| Iran → Bandar Abbas (rail via Turkmenistan) | GULF | Bandar Abbas is **inside** the Strait of Hormuz (closed in 2026) |

**Research question for this phase:** How exposed is Central Asia's overseas trade to each gateway, and what is the shadow price (marginal value) of Middle Corridor and BTC capacity under the 2026 disruptions?

---

## 2. Model changes (instructions for the coding agent)

Follow SPEC.md rules (phase by phase, no invented numbers, all parameters in `config.yaml` with a source or `ASSUMPTION`).

### 2.1 Inland nodes
- Create one inland node per country: `INL_KAZ, INL_UZB, INL_KGZ, INL_TJK, INL_TKM`.
- Their BACI trade with non-land partners (after the existing land rules, HS 71 removed) becomes demand pairs `(INL_c, d)` and `(d, INL_c)` by class, instead of being merged into BLACK.
- Trade with China, Russia and neighbours stays excluded (land trade), as before.
- For Kazakhstan, use two representative origins: **West (Atyrau/Tengiz) for liquid bulk** and **Centre (Karaganda) for dry bulk and general cargo**. For the other countries, use the capital. Document coordinates.
- **Armenia (`INL_ARM`)**, as already written in SPEC §4.6: two gateways, `G_GE_POTI` (rail through Georgia to Poti/Batumi → BLACK) and `G_IR_BND` (through Iran to Bandar Abbas → GULF). Armenia's volumes are small: no capacity limit on its own legs unless a sourced figure is found (they still count against shared gateway capacities).

### 2.2 Gateway routes
A route for `(INL_c → d, class k)` = **land leg** from country c to gateway g's port region + **existing sea route** from that region to d.
- Route cost = `land_cost[c, g, k]` + existing sea cost.
- Route passages = sea passages ∪ a gateway label (`G_RU_BLACK`, `G_RU_BALTIC`, `G_CPC`, `G_MC_POTI`, `G_MC_TURKEY`, `G_BTC`, `G_CN_LYG`, `G_IR_BND`, `G_GE_POTI`).
- Imports use the same gateways in reverse.

### 2.3 Gateway capacity constraints
For each gateway g: total flow (both directions, all countries and classes using g) ≤ `cap[g]`. Report the shadow price of every gateway constraint, exactly as for maritime chokepoints.

### 2.4 Land cost
- **Rail:** `land_cost = rail_usd_per_tkm[k] × rail_km[c, g] + handling_usd_per_t[g]`.
- **Pipeline (liquid only):** `land_cost = pipeline_tariff_per_t_per_1000km × km / 1000`.
- **Rail distance:** use the official TITR distances in §3.2 where they exist. Otherwise use great-circle distance × circuity factor 1.25 (`ASSUMPTION`; sensitivity 1.1 and 1.4).
- Convert KZT to USD at **521.59 KZT/USD** (National Bank of Kazakhstan 2025 annual average, already in `config.yaml`).

### 2.5 Scenarios to run
1. Baseline (2025 capacities).
2. Bosporus closed (now Central Asia can reroute).
3. Russian rail gateways restricted (`G_RU_BLACK` and `G_RU_BALTIC` rail capacity −97% for dry bulk, matching the 2026 coal-transit fall).
4. Hormuz closed. Sea legs from GULF already cross `ormuz`, so the Iranian gateway is cut automatically by the existing chokepoint constraint; check that this happens.
5. Combined 2026 stress: Hormuz + Bab-el-Mandeb + Russian rail restriction.
6. Policy: Middle Corridor at its 10 Mt 2027 target and Kazakh BTC oil at its 7 Mt target, re-run scenarios 2–5.

For each scenario report: Central Asia cost by country (USD and % of GDP), split into **rerouting cost** and **value of lost trade**; flows by gateway; gateway shadow prices.

### 2.6 Validation
Compare modeled 2025 baseline gateway flows with the observed 2025 volumes in §3 (order of magnitude; sign of the largest gateways). Report the table.

### 2.7 Checkpoint 4c
Stop and report: gateway flows (model vs observed), shadow prices per gateway per scenario, Central Asia incidence per scenario, and which gateway is the binding constraint for each country.

---

## 3. Parameters

Verification status:
- **page** = the source page was opened directly during an automated source check on 2026-12-05.
- **excerpt** = text excerpt of the page returned by web search (wording from the page, but the full page was not opened).
- **secondary** = reported by a third-party outlet, not the operator or government.

### 3.1 Oil routes (liquid bulk, Kazakhstan)

| Parameter | Value | Unit | Source | Status |
|---|---|---|---|---|
| CPC capacity, Kazakh section | 72.5 | Mt/yr | [Interfax, 16 Oct 2025](https://interfax.com/newsroom/top-stories/114337/) | excerpt |
| CPC flow, Kazakh oil, 2025 | 64.8 | Mt | Kazakh Energy Ministry via [Times of Central Asia](https://timesca.com/kazakhstans-oil-logistics-trap-higher-prices-limited-gains/) | excerpt |
| CPC deliveries, Q1 2026 vs Q1 2025 | −24.8% | — | [Interfax, 25 May 2026](https://www.interfax.com/newsroom/top-stories/117731/) | excerpt |
| CPC length | 1,511 | km | [Interfax, 1 Oct 2025](https://interfax.com/newsroom/top-stories/114056/) | excerpt |
| Atyrau–Samara flow, Kazakh oil, 2025 | 9.2 | Mt | Kazakh Energy Ministry via [Times of Central Asia](https://timesca.com/kazakhstans-oil-logistics-trap-higher-prices-limited-gains/) | excerpt |
| Atyrau–Samara nominal capacity | ~350,000 | b/d | [OilPrice](https://oilprice.com/Energy/Energy-General/Ukraines-Drone-War-Is-Choking-Kazakhstans-Oil-Exports.amp.html) | secondary |
| Kazakh oil via Aktau → Baku → BTC, 2025 | 1.263 | Mt | [KazTransOil, 16 Jan 2026](https://kaztransoil.kz/en/press_centre/news/5629-kaztransoils-consolidated-crude-oil-transportation-volume-in-2025-totaled-47033-million-tonnes) | excerpt |
| Kazakh BTC transit, agreed annual volume | 2.2 | Mt/yr | [Daryo, 28 Jan 2025](https://daryo.uz/en/2025/01/28/kazakhstan-sends-first-kashagan-oil-shipment-via-baku-tbilisi-ceyhan-pipeline-1208873/) | excerpt |
| Kazakh BTC target | 7 | Mt/yr | [S&P Global](https://www.spglobal.com/energy/en/news-research/latest-news/crude-oil/100126-kazakhstan-targets-7-million-mtyear-of-crude-via-btc-pipeline) | excerpt |
| BTC total capacity | 50 | Mt/yr | [Interfax, 17 Sep 2025](https://interfax.com/newsroom/top-stories/113851/) | excerpt |
| KazTransOil regulated pipeline tariff, 2026 | 4,963.25 | KZT/t per 1,000 km | [KazTransOil tariffs page](https://kaztransoil.kz/en/to_customers/tariffs/tariffs_for_oil_transportation_sevices) | excerpt |
| KazTransOil export tariff, Kenkiyak–Atyrau (upper bound) | 11,300 | KZT/t per 1,000 km | [Interfax, 20 May 2025](https://interfax.com/newsroom/top-stories/111535/) | excerpt |
| CPC tariff | not found | — | use KazTransOil tariff × CPC length | **ASSUMPTION** |

Model mapping: `G_CPC` → BLACK (Novorossiysk), cap 72.5. Atyrau–Samara → Transneft → BALTIC (Ust-Luga), cap ≈ 17 Mt/yr from 350,000 b/d (secondary; sensitivity ±30%). `G_BTC` → MED_E (Ceyhan), cap 2.2 (base) / 7 (policy scenario).

### 3.2 Rail tariffs — official Middle Corridor (TITR) rates, 2026

Source: [TITR wagon cargo tariffs 2026](https://middlecorridor.com/images/tariffs/2026/6-en-fix.pdf) — **page**. Rates are USD per tonne and **exclude rolling stock, Batumi/Poti port charges and forwarding fees**. Valid 1 Jan – 31 Dec 2026.

| Cargo | Route | km | Days | USD/t | Implied USD/t-km |
|---|---|---|---|---|---|
| Coal | Zhana-Karagandy → Batumi/Poti | 3,550 | 17 | 58.59 | 0.0165 |
| Ferrosilicon | Karagandy → Batumi/Poti | 3,550 | 17 | 94.51 | 0.0266 |
| Non-ferrous metals | Oskemen → Batumi/Poti | 4,669 | 14 | 140.28 | 0.0300 |
| Not specified | Kostanay → Batumi/Poti | 3,151 | 13 | 67.00 | 0.0213 |
| LPG | Kulsary → Batumi/Poti | 2,025 | 9 | 140.06 | 0.0692 |
| Ammonium phosphate | Kuryk port → Batumi/Poti | 1,250 | 5 | 48.86 | 0.0391 |
| Coal | Zhana-Karagandy → Kars → Erzurum (Türkiye) | 3,742 | 9 | 77.64 | 0.0207 |

Suggested class rates (derived from the table): dry bulk **0.0165 USD/t-km** (coal), general cargo **0.028 USD/t-km** (mean of ferrosilicon and non-ferrous metals), liquid by rail **0.069 USD/t-km** (LPG). Mark as derived from the TITR source.

Cross-check: KTZ 2025 freight revenue KZT 2,463,197 million ÷ 288.8 bn t-km ≈ **KZT 8.53 per t-km** ([KTZ HKEX filing](https://www1.hkexnews.hk/app/sehk/2026/108706/a134799/sehk26063003561.pdf), **page**; derived, includes ancillary charges). At 521.59 KZT/USD this is ≈ **0.0164 USD/t-km**, almost the same as the TITR coal rate (0.0165). Report this agreement as a check on the rail cost.

### 3.3 Container rates, Middle Corridor (for the general-cargo sensitivity)

| Route | Value | Date | Source | Status |
|---|---|---|---|---|
| Xi'an → Alyat (Baku) | 6,450–6,900 USD/FEU | June 2026 | TCRC via [Georgia Today](https://georgiatoday.ge/?p=107402) | excerpt |
| Xi'an → Baku | 5,600–5,700 USD/FEU | Aug 2025 | Argus via [index1520](https://index1520.com/en/analytics/monitoring-logisticheskogo-rynka-evrazii-sentyabr-2025-vypusk-13) | excerpt (secondary) |

### 3.4 Gateway volumes and capacities

| Gateway | 2025 observed flow | Capacity to use | Source | Status |
|---|---|---|---|---|
| Middle Corridor (TITR), total | 4.12 Mt (4.48 Mt in 2024); ~77,000 TEU | base = 4.5 Mt (2024 peak, **ASSUMPTION** as current capacity); policy = 10 Mt (2027 target) | [Astana Times, Mar 2026](https://astanatimes.com/2026/03/trans-caspian-transport-route-cargo-volumes-increase-fivefold-in-seven-years/); target: [Caliber](https://caliber.az/en/post/kazakhstani-official-middle-corridor-key-eurasian-trade-route) | excerpt |
| Kazakh exports in transit through Russia (rail) | 21.5 Mt | base = 21.5 Mt × 1.2 headroom (**ASSUMPTION**) | [KTZ, 2026](https://railways.kz/en/news2026/ktz-actively-modernizes-its-main-rail-network/freight-traffic-volume-between-kazakhstan-and-russia-demonstrate/) | excerpt |
| …of which coal to third countries via Russian ports | 11.7 Mt | — | [Times of Central Asia, 12 Nov 2026](https://timesca.com/kazakhstan-coal-loses-access-russian-ports/) | excerpt |
| Kazakh coal transit to Europe via Russia, Aug→Oct 2026 | 1 Mt → 0.03 Mt (−97%) | scenario 3 | [Times of Central Asia](https://timesca.com/?p=60556) | excerpt |
| Ust-Luga coal handling charge | 19.80 USD/t (Nov 2026) | `handling_usd_per_t` for G_RU_BALTIC | [Times of Central Asia, 12 Nov 2026](https://timesca.com/kazakhstan-coal-loses-access-russian-ports/) | excerpt |
| China–Kazakhstan Lianyungang base | 5.16 Mt; 271,700 TEU | base = 5.16 Mt × 1.5 (**ASSUMPTION**) | [DKNews](https://dknews.kz/en/articles-in-english/383332-from-lianyungang-to-aktau-how-kazakhstan-and-china); TEU: Ministry of Transport via [Times of Central Asia](https://timesca.com/china-black-sea-kazakhstan-logistics-network/) | excerpt |
| Kazakhstan–Iran North–South corridor | 3.5 Mt | base = 3.5 Mt × 1.5 (**ASSUMPTION**) | [Qazinform](https://qazinform.com/amp/kazakhstan-iran-vow-to-boost-development-of-transport-corridors-ports-925860/) | excerpt |
| Uzbek cargo via Turkmenistan into Iran | 1.5 Mt | add to Iranian gateway | [Eurasianet](https://eurasianet.org/turkmenistans-expanding-freight-transport-towards-iran-and-opportunities-for-uzbekistan) | excerpt |
| Caspian vessels' usable load | 75–80% of capacity | Middle Corridor cost multiplier 1/0.775 on the Caspian leg (**ASSUMPTION** for the split) | Caspian Policy Center via [Times of Central Asia](https://timesca.com/?p=55733) | excerpt |

---

## 4. Limitations to record

- Gateway capacities other than CPC and BTC are **observed flows plus headroom**, not engineering capacities. Report sensitivity (headroom ×1.0, ×1.5, ×2.0).
- TITR tariffs exclude rolling stock and port charges; Russian, Chinese and Iranian rail tariffs are approximated with the TITR per-t-km rates.
- Representative origin points simplify each country's geography.
- Demand stays fixed: the model does not let Central Asian exporters switch buyers (for example, sell oil to China instead of Europe).
- Gateway restrictions in 2026 come from news reports, not official statistics.
