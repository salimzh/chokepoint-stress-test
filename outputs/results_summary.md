# Results summary — Checkpoint 4b follow-ups

All money is in USD per year (2024 trade, BACI HS22 V202601). Tonnes are per year. Observed tonnes come from IMF PortWatch (data as of 2026-11-29). "2019–23" means the pre-crisis mean, 2019-01-01 to 2023-10-31; "Jan–Oct 2023" means 2023-01-01 to 2023-10-31. Tables are in `outputs/tables/` (columns: `docs/data_dictionary.md` §5).

Changes since Checkpoint 4b:
- Only crude oil (HS 2709) may use the bypass pipelines. The pipelines keep the total EIA capacity and stay open at baseline; use and spare capacity are reported.
- Trade inside continental Europe (EU, Moldova, Ukraine, Belarus, Western Balkans, Switzerland, Norway) is land trade.
- In each validation window, every chokepoint whose observed change is beyond ±20% is capped too, except Suez, the Cape of Good Hope and the Southeast Asian straits. This caps the Bosporus in stage 2 of 2026.
- New classification: non-substitutable when lost trade is more than 50% of the closure cost. The lost-trade share (substitutability index, 0–100%) is reported for every scenario.
- The general-cargo shipping cost uses the Drewry composite index (the Shanghai–Rotterdam rate is the lower bound).
- Central Asia and Armenia are in `incidence.csv` with `provisional` = True.

## Baseline and calibration (in-sample)

| Quantity | Value |
|---|---|
| Sea demand kept in the model (BACI, before scaling) | 10.09 bn t, 13.93 tn USD |
| of which energy (HS 27 except electricity) | 4.50 bn t (44.6%) |
| of which crude oil (HS 2709) | 1.72 bn t (17.1%) |
| Trade removed only by the continental Europe rule | 1.79% of world tonnes, 1.64% of world value |
| Scale factor s (Malacca + Suez + Panama: observed 3,858 Mt / modeled 3,122 Mt) | 1.2356 |
| Panama friction f (fitted so that baseline Panama flow ≈ observed 321.7 Mt) | 2.64 USD/t (modeled flow 322.6 Mt) |
| Total cost (LP objective) | 307.09 bn |
| Shipper cost (incl. tolls) / real resource cost (excl. tolls) | 307.06 bn / 294.63 bn (friction 0.85 bn, pipeline tariffs 1.06 bn) |
| Toll revenue: Suez (Egypt) / Panama (Panama) | 8.71 bn / 3.72 bn |
| Toll revenue check, modeled / official (sanity check only) | Suez 1.09, Panama 1.11 |
| Canal authority cargo vs PortWatch tonnes | Suez 1,177 vs 1,001 Mt; Panama 290 vs 322 Mt |
| Unserved trade | 2.61 Mt (0.06 bn USD) |
| Binding constraints | no chokepoint, no pipeline; 224 of 912 Panama ship-size rows |
| Modeled vs observed tonnes, 9 rows (Southeast Asian straits combined) | Pearson r 0.978, Spearman ρ 0.933 |
| Modeled vs observed tonnes, 10 rows (single straits) | Pearson r 0.896, Spearman ρ 0.903 |

Bypass pipelines at baseline (crude oil only; capacity = EIA total):

| Pipelines | Capacity | Used | Spare |
|---|---|---|---|
| Saudi East-West + UAE Abu Dhabi | 234.0 Mt | 94.0 Mt (40%) | 140.1 Mt |
| Goreh–Jask (Iran) | 14.9 Mt | 0 | 14.9 Mt |
| SUMED (Egypt) | 124.5 Mt | 117.3 Mt (94%) | 7.2 Mt |

BACI crude exports from the pipeline exit regions, before scaling: Saudi Arabia from the Red Sea 90.2 Mt, UAE from the Gulf of Oman 32.7 Mt.

## 4.1 Validation A — Red Sea crisis 2024 (out-of-sample)

Bab-el-Mandeb and Panama are capped at their observed 2024 change. The ±20% rule adds no other chokepoint.
- Relative caps (primary): 591.9 Mt and 272.6 Mt.
- Absolute caps (robustness): 424.1 Mt and 271.9 Mt.

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −51.2% | −60.2% | −60.4% | −55.4% |
| Bab-el-Mandeb (capped) | −58.4% | −66.0% | −58.4% | −70.2% |
| Cape of Good Hope | +82.8% | +73.0% | +44.0% | +52.9% |
| Panama (capped) | −15.5% | −14.2% | −15.5% | −15.7% |
| **Southeast Asian straits** | +21.1% | +4.3% | +0.5% | +0.5% |
| of which Malacca | +22.4% | +3.5% | −16.3% | −21.2% |
| of which Sunda + Lombok | +18.1% | +6.2% | +21.5% | +27.8% |

Fit on the three compared, uncapped rows (Suez, Cape, Southeast Asian straits), as mean absolute error and signs right:

| Caps | vs 2019–23 | vs Jan–Oct 2023 |
|---|---|---|
| Relative | 22.9 pp, signs 3 of 3 | 11.0 pp, 3 of 3 |
| Absolute | 18.2 pp, 3 of 3 | 9.6 pp, 3 of 3 |

| Caps | Δ total cost | Δ real resource cost | Suez tolls | Panama tolls | Lost-trade share |
|---|---|---|---|---|---|
| Relative | +6.60 bn | +12.44 bn | −5.26 bn | −0.58 bn | 0% |
| Absolute | +11.55 bn | +16.96 bn | −4.83 bn | −0.58 bn | 0% |

## 4.2 Validation B — 2026 (out-of-sample)

Both stages cap Hormuz and Bab-el-Mandeb at their observed change in the window. The ±20% rule adds nothing in stage 1 and adds the Bosporus in stage 2.

**Stage 1** (2026-03-02 to 07-19): Hormuz −92.6%, Bab-el-Mandeb −50.5%.

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −44.8% | −55.0% | −53.1% | −61.3% |
| Cape of Good Hope | +102.4% | +91.5% | +24.6% | +34.6% |
| Southeast Asian straits | +20.4% | +3.8% | −15.3% | −15.5% |

**Stage 2** (2026-07-20 to 11-29): Hormuz −97.6%, Bab-el-Mandeb −66.5%, Bosporus −48.4% (all capped).

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −40.0% | −51.1% | −63.2% | −68.5% |
| Cape of Good Hope | +82.4% | +72.6% | +31.1% | +37.0% |
| Southeast Asian straits | +19.1% | +2.6% | −17.6% | −18.4% |

Mean absolute error on the three compared rows:

| Stage | Relative caps, vs 2019–23 | Relative caps, vs Jan–Oct 2023 | Absolute caps, vs 2019–23 | Absolute caps, vs Jan–Oct 2023 |
|---|---|---|---|---|
| Stage 1 | 40.6 pp | 29.3 pp | 40.1 pp | 27.5 pp |
| Stage 2 | 37.1 pp | 24.6 pp | 37.1 pp | 24.7 pp |

Signs are right on 2 of 3 rows in every case; the Southeast Asian straits row has the wrong sign.

| Stage, relative caps | Δ total cost | Lost trade | Unserved | of which energy | Lost-trade share |
|---|---|---|---|---|---|
| Stage 1 | +326.82 bn (absolute caps: +347.81 bn) | 339.42 bn | 1,173.1 Mt (678.89 bn USD) | 887.5 Mt (545.14 bn USD) | 98% (absolute: 97%) |
| Stage 2 | +455.60 bn (absolute caps: +472.29 bn) | 470.10 bn | 1,458.8 Mt (940.27 bn USD) | 963.4 Mt (562.26 bn USD) | 97% (absolute: 97%) |

## 4.3 Closure value and 4.5 combined scenarios

Δ social cost = real resource cost + lost trade (tolls excluded) = rerouting + net lost trade, where net lost trade = lost trade + saved shipping. The substitutability index is the lost-trade share: net lost trade / Δ social cost. Non-substitutable when it is above 50%.

| Rank | Closed | Δ total | Δ social | Rerouting | Lost trade | Saved shipping | Net lost trade | Lost-trade share | Class | Unserved (Mt) | Still served (Mt of its trade) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Hormuz | 544.64 bn | 545.72 bn | 1.16 bn | 565.90 bn | −21.35 bn | 544.56 bn | 100% | non-substitutable | 1,279.7 | 249.0 of 1,432.1 |
| 2 | Bosporus | 203.48 bn | 204.83 bn | 0.00 bn | 211.70 bn | −6.86 bn | 204.83 bn | 100% | non-substitutable | 469.8 | 0 of 467.2 |
| 3 | Gibraltar | 53.15 bn | 52.88 bn | 45.44 bn | 9.67 bn | −2.22 bn | 7.44 bn | 14% | substitutable | 159.3 | 1,550.6 of 1,685.0 |
| 4 | Bab-el-Mandeb | 31.59 bn | 38.09 bn | 38.09 bn | 0 | 0 | 0 | 0% | substitutable | 2.6 | all |
| 5 | Suez | 26.05 bn | 34.20 bn | 34.20 bn | 0 | 0 | 0 | 0% | substitutable | 2.6 | all |
| 6 | Panama | 8.39 bn | 11.46 bn | 11.46 bn | 0 | 0 | 0 | 0% | substitutable | 2.6 | all |
| 7 | Malacca | 6.62 bn | 6.88 bn | 6.88 bn | 0 | 0 | 0 | 0% | substitutable | 2.6 | all |
| — | Hormuz + Bab-el-Mandeb | 572.63 bn | 579.74 bn | 35.18 bn | 565.90 bn | −21.35 bn | 544.56 bn | 94% | non-substitutable | 1,279.7 | 1,507.1 of 2,690.2 |
| — | Suez + Panama | 36.15 bn | 48.58 bn | 48.58 bn | 0 | 0 | 0 | 0% | substitutable | 2.6 | all |

(2.6 Mt is unserved already at baseline.)

Robustness note, the earlier log rule (USD per tonne). It gives the same class in all nine scenarios:

| Closed | Average shadow price (Δ total / baseline tonnes) | Rerouting premium | Lost-trade penalty | Class (log rule) |
|---|---|---|---|---|
| Hormuz | 380.32 | 4.66 | 429.44 | non-substitutable |
| Bosporus | 435.57 | — (nothing still served) | 453.15 | non-substitutable |
| Gibraltar | 31.54 | 29.56 | 1,402.22 | substitutable |
| Bab-el-Mandeb | 22.20 | 22.20 | 1,597.79 | substitutable |
| Suez | 20.30 | 20.30 | 1,736.19 | substitutable |
| Panama | 26.00 | 26.00 | 2,334.29 | substitutable |
| Malacca | 2.94 | 2.94 | 1,081.41 | substitutable |
| Hormuz + Bab-el-Mandeb | 212.86 | 19.34 | 1,022.55 | non-substitutable |
| Suez + Panama | 22.52 | 22.52 | 1,855.40 | substitutable |

Bypass pipeline use when a chokepoint is closed (Mt/yr; capacity 234.0 / 14.9 / 124.5):

| Closed | East-West + Abu Dhabi | Goreh–Jask | SUMED |
|---|---|---|---|
| none (baseline) | 94.0 | 0 | 117.3 |
| Hormuz | 234.0 (full) | 14.9 (full) | 23.3 |
| Bab-el-Mandeb | 94.0 | 0 | 124.5 (full) |
| Gibraltar | 32.6 | 0 | 124.5 (full) |
| Hormuz + Bab-el-Mandeb | 234.0 (full) | 14.9 (full) | 113.7 |

The Suez closure lowers Egypt's toll revenue by 8.71 bn. The Panama closure lowers Panama's by 3.72 bn.

## 4.4 Value curves (shadow price, USD per tonne of capacity)

| Chokepoint | Binds from (share of capacity) | at 80% | at 50% | at 20% | Lost-trade share at 50% |
|---|---|---|---|---|---|
| Hormuz | 70% | 0 | 270.59 | 291.52 | 98% |
| Bosporus | 60% | 0 | 90.18 | 292.36 | 100% |
| Gibraltar | 80% | 2.20 | 20.65 | 34.93 | 0% |
| Bab-el-Mandeb | 90% | 2.65 | 10.06 | 36.22 | 0% |
| Suez | 80% | 1.43 | 8.79 | 36.01 | 0% |
| Panama | 70% | 0 | 6.27 | 41.30 | 0% |
| Malacca | 60% | 0 | 1.42 | 1.98 | 0% |

## 4.6 Country incidence (cost / GDP)

Kazakhstan, Kyrgyzstan, Tajikistan, Turkmenistan, Uzbekistan and Armenia are `provisional` until Phase 4c gives them land gateways. They are left out of the top lists below and shown separately.

| Scenario | Top 3 countries | Top provisional country |
|---|---|---|
| Hormuz | BHR 17.26%, ARE 16.94%, KWT 16.36% | ARM 0.37% |
| Bosporus | GEO 7.23%, BGR 6.56%, UKR 6.35% | KGZ 9.17% (TKM 8.56%, ARM 8.32%) |
| Gibraltar | MAR 1.06%, LBY 0.92%, TUN 0.67% | KAZ 0.24% |
| Bab-el-Mandeb | EGY 2.09%, MHL 2.03%, ERI 1.04% | TKM 0.24% |
| Suez | EGY 2.58%, MHL 1.63%, MLT 0.28% | TKM 0.24% |
| Panama | PAN 4.25%, NIC 0.25%, SLV 0.16% | 0.00% |
| Malacca | EGY 0.17%, OMN 0.09%, DJI 0.06% | TKM 0.03% |
| Hormuz + Bab-el-Mandeb | BHR 17.26%, ARE 16.96%, KWT 16.36% | ARM 0.51% |
| Suez + Panama | PAN 4.25%, EGY 2.58%, MHL 1.67% | TKM 0.24% |

Moldova is fourth for the Bosporus (5.98%), down from first (13.20%) at Checkpoint 4b: its trade with EU countries and Ukraine is now land trade.

## 4.8 Sensitivity

29 runs besides the base run. Each run re-fits s and f and redoes the 7 closures (575 s in all).

- Spearman ρ of the closure values against the base run is ≥ 0.964 in all 29 runs.
- The ranking is unchanged in 27 runs. In the other 2, Panama and Malacca (ranks 6 and 7) swap: liquid-bulk shipping cost high, and general-cargo Panama share ×0.5.
- The order of ranks 1–5 is the same in all 29 runs.
- The class is the same as in the base run in 28 of 29 runs. In the capacity percentile 49.5 run, Gibraltar (lost-trade share 70%) and Bab-el-Mandeb (51%) become non-substitutable; Suez stays substitutable (13%).
- Lost-trade share: Hormuz and Bosporus 100% in every run. Gibraltar 0–70% (50% with shipping cost ×0.5, just below the threshold). Bab-el-Mandeb 0–6% except 51% at capacity percentile 49.5. Suez 0% except 13% at capacity percentile 49.5. Panama and Malacca 0% (at most 1%).
- Robustness note: the old log rule gives a different class in 2 of 210 closures, both in the capacity percentile 49.5 run (Gibraltar and Bab-el-Mandeb, substitutable under the log rule).

| Hormuz closure value | |
|---|---|
| Lost-trade factor 0.25 / 0.5 (base) / 0.75 / 1.0 | 264.18 / 544.64 / 827.29 / 1,109.40 bn |
| Pipeline capacity ×0.5 / no pipelines | 571.65 / 598.39 bn |
| Pipeline tariff ×0.5 / ×1.5 | 544.47 / 544.97 bn |

- Pipelines at baseline change with the parameters. East-West + Abu Dhabi carries 94.0 Mt at base, but 0 Mt with the pipeline tariff ×1.5 or with the shipping cost ×0.5, and 234.0 Mt (full) at capacity percentile 49.5. SUMED carries 117.3 Mt at base and is full in two runs: shipping cost ×0.5 (124.5 Mt) and pipeline capacity ×0.5 (62.2 Mt).
- Panama closure value ranges from 4.85 bn (general-cargo Panama share ×0.5) to 10.41 bn (holding rate ×1.5).
- Re-fitted Panama friction ranges from 0 USD/t (shipping cost ×0.5, capacity percentile 49.5) to 8.64 USD/t (liquid-bulk shipping cost high).
- The general-cargo shipping cost range is narrow on the high side (central 0.00606, high 0.00608 USD per tonne-mile): the closure values of the "general high" run are within 0.06 bn of the base run. The low value (0.00467, Shanghai–Rotterdam) lowers the Suez closure from 26.05 to 22.65 bn.
- Europe–US run: 90.5 Mt (before scaling) moved off US_W.
  - With f re-fitted: f = 1.76 USD/t, Panama flow 322.5 Mt, Panama closure 7.06 bn (base 8.39 bn).
  - With f fixed at 2.64: Panama flow 295.1 Mt, Panama closure 6.84 bn.

## Five findings

1. Closing Hormuz raises total cost by 544.64 bn per year. Its social cost of 545.72 bn is 1.16 bn rerouting and 544.56 bn net lost trade (565.90 bn lost trade, −21.35 bn saved shipping): lost-trade share 100%, non-substitutable. 1,279.7 Mt goes unserved. 249.0 Mt of its 1,432.1 Mt is still served, with East-West + Abu Dhabi (234.0 Mt) and Goreh–Jask (14.9 Mt) full. The Bosporus is the only other non-substitutable chokepoint: 203.48 bn, lost-trade share 100%, none of its 467.2 Mt still served.
2. Gibraltar, Bab-el-Mandeb, Suez, Panama and Malacca are substitutable, with lost-trade shares of 14%, 0%, 0%, 0% and 0%. Their social costs are 52.88, 38.09, 34.20, 11.46 and 6.88 bn. In 28 of 29 sensitivity runs the classes stay the same. At capacity percentile 49.5, Gibraltar (70%) and Bab-el-Mandeb (51%) become non-substitutable.
3. In the 2024 Red Sea validation with relative caps, the model predicts −60.4% at Suez and +44.0% at the Cape of Good Hope. Observed: −51.2% and +82.8% against 2019–23; −60.2% and +73.0% against Jan–Oct 2023. For the Southeast Asian straits it predicts +0.5%; observed +21.1% and +4.3%. Mean absolute error: 22.9 pp against 2019–23, 11.0 pp against Jan–Oct 2023.
4. In both 2026 stages the model underpredicts the Cape: +24.6% and +31.1%, against observed +102.4% and +82.4% (2019–23). It gets the sign of the Southeast Asian straits wrong: −15.3% and −17.6%, against observed +20.4% and +19.1% (+3.8% and +2.6% against Jan–Oct 2023). Mean absolute error: 40.6 pp and 37.1 pp (stage 2 with the Bosporus capped at −48.4%). Lost trade is 98% and 97% of the social cost.
5. The Hormuz closure costs Bahrain 17.26% of GDP, the United Arab Emirates 16.94%, Kuwait 16.36%, Qatar 15.37% and Iraq 15.02%. A Suez closure costs Egypt 2.58% of GDP, mostly toll revenue (8.71 of 9.42 bn). A Panama closure costs Panama 4.25% (toll revenue 3.72 of 3.84 bn).
