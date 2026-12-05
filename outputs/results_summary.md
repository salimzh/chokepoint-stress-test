# Results summary — Checkpoint 4b

All money is in USD per year (2024 trade, BACI HS22 V202601). Tonnes are per year. Observed tonnes come from IMF PortWatch (data as of 2026-11-29). "2019–23" means the pre-crisis mean, 2019-01-01 to 2023-10-31; "Jan–Oct 2023" means 2023-01-01 to 2023-10-31. Tables are in `outputs/tables/` (columns: `docs/data_dictionary.md` §5).

Changes since Checkpoint 4:
- HS 71 is dropped as air cargo.
- Bypass pipelines are added for liquid bulk (Saudi East-West + UAE Abu Dhabi, Goreh–Jask, SUMED).
- Validation caps are relative to the model's baseline (absolute caps are the robustness check).
- Stage 1 of 2026 also caps Bab-el-Mandeb.
- The liquid bulk shipping cost uses the VLCC five-year average.

## Baseline and calibration (in-sample)

| Quantity | Value |
|---|---|
| Sea demand kept in the model (BACI, before scaling) | 10.20 bn t, 14.15 tn USD |
| of which energy (HS 27 except electricity) | 4.53 bn t (44.4%) |
| Scale factor s (Malacca + Suez + Panama: observed 3,858 Mt / modeled 3,119 Mt) | 1.2370 |
| Panama friction f (fitted so that baseline Panama flow ≈ observed 321.7 Mt) | 2.73 USD/t (modeled flow 324.3 Mt) |
| Total cost (LP objective) | 287.78 bn |
| Shipper cost (incl. tolls) / real resource cost (excl. tolls) | 287.75 bn / 275.33 bn (friction 0.89 bn, pipeline tariffs 1.48 bn) |
| Toll revenue: Suez (Egypt) / Panama (Panama) | 8.68 bn / 3.74 bn |
| Toll revenue check, modeled / official (sanity check only) | Suez 1.08, Panama 1.12 |
| Canal authority cargo vs PortWatch tonnes | Suez 1,177 vs 1,001 Mt; Panama 290 vs 322 Mt |
| Unserved trade | 2.61 Mt (0.06 bn USD) |
| Pipelines used / capacity | East-West + Abu Dhabi 171.8 / 234.0 Mt; Goreh–Jask 0 / 14.9 Mt; SUMED 124.5 / 124.5 Mt |
| Binding constraints | SUMED (4.79 USD/t); no chokepoint; 195 Panama ship-size rows |
| Modeled vs observed tonnes, 9 rows (Southeast Asian straits combined) | Pearson r 0.978, Spearman ρ 0.933 |
| Modeled vs observed tonnes, 10 rows (single straits) | Pearson r 0.897, Spearman ρ 0.903 |

## 4.1 Validation A — Red Sea crisis 2024 (out-of-sample)

Bab-el-Mandeb and Panama are capped at their observed 2024 change.
- Relative caps (primary): 562.8 Mt and 274.1 Mt.
- Absolute caps (robustness): 424.1 Mt and 271.9 Mt.

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −51.2% | −60.2% | −57.8% | −52.5% |
| Bab-el-Mandeb (capped) | −58.4% | −66.0% | −58.4% | −68.6% |
| Cape of Good Hope | +82.8% | +73.0% | +42.1% | +49.4% |
| Panama (capped) | −15.5% | −14.2% | −15.5% | −16.2% |
| **Southeast Asian straits** | +21.1% | +4.3% | +0.7% | +0.7% |
| of which Malacca | +22.4% | +3.5% | −16.8% | −21.5% |
| of which Sunda + Lombok | +18.1% | +6.2% | +22.8% | +28.7% |

Fit on the three compared, uncapped rows (Suez, Cape, Southeast Asian straits), as mean absolute error and signs right:

| Caps | vs 2019–23 | vs Jan–Oct 2023 |
|---|---|---|
| Relative | 22.6 pp, signs 3 of 3 | 12.3 pp, 3 of 3 |
| Absolute | 18.3 pp, 3 of 3 | 11.7 pp, 3 of 3 |

| Caps | Δ total cost | Δ real resource cost | Suez tolls | Panama tolls |
|---|---|---|---|---|
| Relative | +6.34 bn | +11.94 bn | −5.02 bn | −0.58 bn |
| Absolute | +10.29 bn | +15.45 bn | −4.55 bn | −0.60 bn |

## 4.2 Validation B — 2026 (out-of-sample)

Both stages cap Hormuz and Bab-el-Mandeb at their observed change in the window.

**Stage 1** (2026-03-02 to 07-19): Hormuz −92.6%, Bab-el-Mandeb −50.5%. Relative caps:

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model |
|---|---|---|---|
| Suez | −44.8% | −55.0% | −56.4% |
| Cape of Good Hope | +102.4% | +91.5% | +27.4% |
| Southeast Asian straits | +20.4% | +3.8% | −16.4% |

**Stage 2** (2026-07-20 to 11-29): Hormuz −97.6%, Bab-el-Mandeb −66.5%. Relative caps:

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model |
|---|---|---|---|
| Suez | −40.0% | −51.1% | −62.9% |
| Cape of Good Hope | +82.4% | +72.6% | +38.0% |
| Southeast Asian straits | +19.1% | +2.6% | −17.5% |
| Bosporus (not compared) | −48.4% | −46.1% | −1.7% |

Mean absolute error on the three compared rows:

| Stage | Relative caps, vs 2019–23 | Relative caps, vs Jan–Oct 2023 | Absolute caps, vs 2019–23 | Absolute caps, vs Jan–Oct 2023 |
|---|---|---|---|---|
| Stage 1 | 41.2 pp | 28.6 pp | 41.7 pp | 29.1 pp |
| Stage 2 | 34.6 pp | 22.1 pp | 32.6 pp | 20.1 pp |

Signs are right on 2 of 3 rows in every case; the Southeast Asian straits row has the wrong sign.

| Stage, relative caps | Δ total cost | Lost trade | Unserved | of which energy |
|---|---|---|---|---|
| Stage 1 | +325.71 bn (absolute caps: +341.43 bn) | 337.05 bn | 1,180.5 Mt (674.16 bn USD) | 888.8 Mt (530.04 bn USD) |
| Stage 2 | +430.98 bn (absolute caps: +440.32 bn) | 440.23 bn | 1,249.2 Mt (880.51 bn USD) | 889.0 Mt (530.75 bn USD) |

## 4.3 Closure value and 4.5 combined scenarios

The table shows Δ social cost (real resource cost + lost trade, tolls excluded) and its three parts.

| Rank | Closed | Δ total | Δ social | Rerouting | Lost trade | Saved shipping | Unserved (Mt) | Still served (Mt of its trade) |
|---|---|---|---|---|---|---|---|---|
| 1 | Hormuz | 539.23 bn | 540.38 bn | 0.75 bn | 558.69 bn | −19.06 bn | 1,281.4 | 161.2 of 1,356.0 |
| 2 | Bosporus | 236.04 bn | 237.41 bn | 0.00 bn | 244.44 bn | −7.03 bn | 538.9 | 0 of 536.3 |
| 3 | Gibraltar | 55.51 bn | 55.11 bn | 44.89 bn | 12.84 bn | −2.62 bn | 199.0 | 1,606.5 of 1,759.2 |
| 4 | Bab-el-Mandeb | 27.48 bn | 33.59 bn | 33.59 bn | 0 | 0 | 2.6 | all |
| 5 | Suez | 22.33 bn | 30.62 bn | 30.62 bn | 0 | 0 | 2.6 | all |
| 6 | Panama | 7.11 bn | 10.21 bn | 10.21 bn | 0 | 0 | 2.6 | all |
| 7 | Malacca | 6.06 bn | 6.49 bn | 6.49 bn | 0 | 0 | 2.6 | all |
| — | Hormuz + Bab-el-Mandeb | 564.44 bn | 571.17 bn | 31.54 bn | 558.69 bn | −19.06 bn | 1,281.4 | 1,423.8 of 2,618.7 |
| — | Suez + Panama | 30.84 bn | 43.25 bn | 43.25 bn | 0 | 0 | 2.6 | all |

(2.6 Mt is unserved already at baseline.)

Classification, in USD per tonne:

| Closed | Average shadow price (Δ total / baseline tonnes) | Rerouting premium | Lost-trade penalty | Class |
|---|---|---|---|---|
| Hormuz | 397.67 | 4.65 | 432.72 | non-substitutable |
| Bosporus | 440.10 | — (nothing still served) | 455.77 | non-substitutable |
| Gibraltar | 31.55 | 28.36 | 1,398.92 | substitutable |
| Bab-el-Mandeb | 20.31 | 20.31 | 1,662.54 | substitutable |
| Suez | 17.48 | 17.48 | 1,733.86 | substitutable |
| Panama | 21.92 | 21.92 | 2,321.05 | substitutable |
| Malacca | 2.69 | 2.69 | 1,081.28 | substitutable |
| Hormuz + Bab-el-Mandeb | 215.55 | 18.23 | 1,041.28 | non-substitutable |
| Suez + Panama | 19.25 | 19.25 | 1,852.11 | substitutable |

The Suez closure lowers Egypt's toll revenue by 8.68 bn. The Panama closure lowers Panama's by 3.74 bn.

## 4.4 Value curves (shadow price, USD per tonne of capacity)

| Chokepoint | Binds from (share of capacity) | at 80% | at 50% | at 20% |
|---|---|---|---|---|
| Hormuz | 60% | 0 | 272.71 | 295.78 |
| Bosporus | 70% | 0 | 128.32 | 295.33 |
| Gibraltar | 90% | 3.35 | 22.03 | 33.94 |
| Bab-el-Mandeb | 80% | 1.76 | 9.64 | 31.49 |
| Suez | 80% | 1.31 | 8.41 | 31.49 |
| Panama | 70% | 0 | 5.12 | 32.40 |
| Malacca | 60% | 0 | 1.42 | 1.96 |

## 4.6 Country incidence (cost / GDP)

Central Asia (KAZ, KGZ, TJK, TKM, UZB) is not reported in this phase, because its results depend on a single Black Sea gateway. The five countries are left out of the lists below; they are still in `incidence.csv`.

| Scenario | Top 3 countries |
|---|---|
| Hormuz | ARE 17.50%, BHR 15.41%, QAT 15.07% |
| Bosporus | MDA 13.20%, UKR 11.87%, ARM 8.34% |
| Gibraltar | MAR 1.24%, LBY 0.87%, LBR 0.69% |
| Bab-el-Mandeb | EGY 1.90%, MHL 1.68%, ERI 1.02% |
| Suez | EGY 2.52%, MHL 1.35%, MLT 0.23% |
| Panama | PAN 4.24%, NIC 0.21%, SLV 0.14% |
| Malacca | EGY 0.17%, OMN 0.08%, ARE 0.06% |
| Hormuz + Bab-el-Mandeb | ARE 17.52%, BHR 15.41%, QAT 15.07% |
| Suez + Panama | PAN 4.24%, EGY 2.52%, MHL 1.38% |

## 4.8 Sensitivity

29 runs besides the base run. Each run re-fits s and f and redoes the 7 closures.

- Spearman ρ of the closure values against the base run is ≥ 0.964 in all 29 runs.
- The ranking is unchanged in 25 runs. In the other 4, Panama and Malacca (ranks 6 and 7) swap: liquid-bulk shipping cost high, general-cargo Panama share ×0.5, and both Europe–US runs.
- The order of ranks 1–5 is the same in all 29 runs.
- The classification is the same in all 29 runs: Hormuz and Bosporus non-substitutable, the other five substitutable.
- Lost trade is 101–108% of the Hormuz and Bosporus closure costs (above 100% because the shipping of the lost trade is saved). For Gibraltar it is 0–78% (78% at capacity percentile 49.5).

| Hormuz closure value | |
|---|---|
| Lost-trade factor 0.25 / 0.5 (base) / 0.75 / 1.0 | 261.85 / 539.23 / 818.58 / 1,097.46 bn |
| Pipeline capacity ×0.5 / no pipelines | 567.95 / 599.58 bn |
| Pipeline tariff ×0.5 / ×1.5 | 539.03 / 541.54 bn |

- Pipelines at baseline change with the parameters. East-West + Abu Dhabi carries 171.8 Mt at base, but 0 Mt with the pipeline tariff ×1.5 or with the shipping cost ×0.5. SUMED is full (124.5 Mt) in every run that has pipelines.
- Panama closure value ranges from 4.24 bn (general-cargo Panama share ×0.5) to 9.12 bn (holding rate ×1.5).
- Re-fitted Panama friction ranges from 0 USD/t (shipping cost ×0.5, capacity percentile 49.5) to 8.54 USD/t (liquid-bulk shipping cost high).
- Europe–US run: 90.5 Mt (before scaling) moved off US_W.
  - With f re-fitted: f = 1.76 USD/t, Panama flow 322.8 Mt, Panama closure 5.99 bn (base 7.11 bn).
  - With f fixed at 2.73: Panama flow 301.4 Mt, Panama closure 5.72 bn.

## Five findings

1. Closing Hormuz raises total cost by 539.23 bn per year. Of the 540.38 bn social cost, 558.69 bn is lost trade, 0.75 bn is rerouting and −19.06 bn is saved shipping. 1,281 Mt goes unserved; 161 Mt of Hormuz trade is still served through the pipelines. Its average shadow price (397.67 USD/t) is close to the lost-trade penalty (432.72 USD/t): non-substitutable. Bosporus is the only other non-substitutable chokepoint (236.04 bn; none of its 536 Mt still served).
2. Gibraltar, Bab-el-Mandeb, Suez, Panama and Malacca are substitutable. Their average shadow price equals the rerouting premium: 31.55, 20.31, 17.48, 21.92 and 2.69 USD/t. Only Gibraltar loses trade (12.84 bn). For Suez and Bab-el-Mandeb the whole closure cost is rerouting: 30.62 bn and 33.59 bn of real resource cost.
3. In the 2024 Red Sea validation with relative caps, the model predicts −57.8% at Suez and +42.1% at the Cape of Good Hope. Observed: −51.2% / +82.8% against 2019–23, and −60.2% / +73.0% against Jan–Oct 2023. For the Southeast Asian straits it predicts +0.7%; observed +21.1% and +4.3%. Mean absolute error: 22.6 pp against 2019–23, 12.3 pp against Jan–Oct 2023.
4. In both 2026 stages the model underpredicts the Cape: +27.4% and +38.0%, against observed +102.4% and +82.4% (2019–23). It gets the sign of the Southeast Asian straits wrong: −16.4% and −17.5%, against observed +20.4% and +19.1% (+3.8% and +2.6% against Jan–Oct 2023). Observed Bosporus tonnes fell 48.4% in stage 2; the model gives −1.7%.
5. The Hormuz closure costs the United Arab Emirates 17.50% of GDP, Bahrain 15.41%, Qatar 15.07% and Iraq 15.01%. A Suez closure costs Egypt 2.52% of GDP, almost all of it toll revenue (8.68 of 9.22 bn). A Panama closure costs Panama 4.24% (toll revenue 3.74 of 3.84 bn).
