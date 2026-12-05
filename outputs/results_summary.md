# Results summary — Checkpoint 4

All money is in USD per year (2024 trade, BACI HS22 V202601). Tonnes are per year. Observed tonnes come from IMF PortWatch (data as of 2026-11-29). Pre-crisis means 2019-01-01 to 2023-10-31. Tables are in `outputs/tables/` (columns: `docs/data_dictionary.md` §5).

## Baseline and calibration (in-sample)

| Quantity | Value |
|---|---|
| Sea demand kept in the model (BACI, before scaling) | 10.21 bn t, 14.88 tn USD |
| of which energy (HS 27 except electricity) | 4.53 bn t (44.4%) |
| Scale factor s (Malacca + Suez + Panama: observed 3,858 Mt / modeled 3,272 Mt) | 1.1791 |
| Panama friction f (fitted so that baseline Panama flow ≈ observed 321.7 Mt) | 4.61 USD/t (modeled flow 319.8 Mt) |
| Total cost (LP objective) | 293.17 bn |
| Shipper cost (incl. tolls) / real resource cost (excl. tolls) | 293.14 bn / 280.16 bn (friction 1.48 bn) |
| Toll revenue: Suez (Egypt) / Panama (Panama) | 9.29 bn / 3.69 bn |
| Toll revenue check, modeled / official (sanity check only) | Suez 1.16, Panama 1.10 |
| Canal authority cargo vs PortWatch tonnes | Suez 1,177 vs 1,001 Mt; Panama 290 vs 322 Mt |
| Unserved trade | 2.49 Mt (0.06 bn USD) |
| Binding constraints | no capacity row; 182 Panama ship-size rows |
| Modeled vs observed tonnes, 10 chokepoints | Pearson r 0.899, Spearman ρ 0.903 |

BACI quantity cleaning changed 21 flows (213.2 → 31.2 Mt). GULF → SEA liquid bulk fell from 193.3 Mt at 283 USD/t to 89.3 Mt at 613 USD/t.

## 4.1 Validation A — Red Sea crisis 2024 (out-of-sample)

Bab-el-Mandeb and Panama are capped at their observed 2024 levels: 424.1 Mt and 271.9 Mt.

| Chokepoint | Observed change | Modeled change | Error (pp) |
|---|---|---|---|
| Suez | −51.2% | −70.4% | −19.2 |
| Bab-el-Mandeb (capped) | −58.4% | −71.4% | −13.0 |
| Cape of Good Hope | +82.8% | +59.5% | −23.3 |
| Panama (capped) | −15.5% | −15.0% | +0.5 |
| Malacca | +22.4% | −21.5% | −43.9 |
| Sunda + Lombok | +18.1% | +28.4% | +10.3 |

- Fit on Suez and the Cape (the compared, uncapped chokepoints): mean absolute error 21.3 pp, signs 2 of 2.
- On all 8 uncapped chokepoints: 17.4 pp, signs 4 of 8.
- Cost change: total +12.12 bn, real resource cost +19.21 bn, Suez tolls −6.55 bn, Panama tolls −0.55 bn.

## 4.2 Validation B — 2026 (out-of-sample)

| Stage (window) | Capped | Suez obs / model | Cape obs / model | Malacca obs / model | Bab-el-Mandeb obs / model |
|---|---|---|---|---|---|
| Hormuz (2026-03-02 to 07-19) | Hormuz at 89.4 Mt (−92.6%) | −44.8% / −16.2% | +102.4% / −3.4% | +16.1% / −33.3% | −50.5% / −15.3% (uncapped) |
| Hormuz + Bab-el-Mandeb (07-20 to 11-29) | Hormuz 28.6 Mt, Bab-el-Mandeb 341.7 Mt | −40.0% / −74.4% | +82.4% / +45.4% | +15.4% / −58.9% | −66.5% / −77.0% (capped) |

| Stage | Δ total cost | Lost trade | Unserved | of which energy |
|---|---|---|---|---|
| Hormuz | +410.29 bn | 433.36 bn | 1,369 Mt (866.8 bn USD) | 1,085 Mt (665.7 bn USD) |
| Hormuz + Bab-el-Mandeb | +535.96 bn | 549.41 bn | 1,430 Mt (1,098.9 bn USD) | 1,085 Mt (665.7 bn USD) |

Mean absolute error on the compared, uncapped chokepoints: 54.8 pp (stage 1, signs 2 of 4) and 48.6 pp (stage 2, signs 2 of 3).

## 4.3 Closure value and 4.5 combined scenarios

| Rank | Closed | Δ total | Δ real resource cost | Δ lost trade | Unserved (Mt) | Unserved energy (Mt) |
|---|---|---|---|---|---|---|
| 1 | Hormuz | 652.37 bn | −25.78 bn | 679.81 bn | 1,458.8 | 1,084.7 |
| 2 | Bosporus | 246.16 bn | −7.36 bn | 254.83 bn | 513.7 | 237.0 |
| 3 | Gibraltar | 55.98 bn | 44.39 bn | 11.39 bn | 180.0 | 106.1 |
| 4 | Bab-el-Mandeb | 30.20 bn | 37.38 bn | 0 | 2.5 | 0 |
| 5 | Suez | 24.96 bn | 33.91 bn | 0 | 2.5 | 0 |
| 6 | Panama | 6.86 bn | 10.00 bn | 0 | 2.5 | 0 |
| 7 | Malacca | 6.37 bn | 6.78 bn | 0 | 2.5 | 0 |
| — | Hormuz + Bab-el-Mandeb | 678.50 bn | 5.91 bn | 679.81 bn | 1,458.8 | 1,084.7 |
| — | Suez + Panama | 33.12 bn | 46.10 bn | 0 | 2.5 | 0 |

The Suez closure lowers Egypt's toll revenue by 9.29 bn. The Panama closure lowers Panama's by 3.69 bn.

## 4.4 Value curves (shadow price, USD per tonne of capacity)

| Chokepoint | Binds from (share of capacity) | at 80% | at 50% | at 20% |
|---|---|---|---|---|
| Hormuz | 70% | 0 | 281.01 | 296.52 |
| Bosporus | 60% | 0 | 121.28 | 291.13 |
| Gibraltar | 80% | 3.82 | 21.06 | 36.83 |
| Bab-el-Mandeb | 90% | 4.42 | 12.16 | 34.73 |
| Suez | 80% | 3.57 | 9.32 | 31.67 |
| Panama | 60% | 0 | 5.97 | 29.17 |
| Malacca | 50% | 0 | 1.45 | 2.36 |

## 4.6 Country incidence (cost / GDP)

| Scenario | Top 3 countries | Central Asia (KAZ, KGZ, TJK, TKM, UZB) |
|---|---|---|
| Hormuz | ARE 24.5%, KWT 16.9%, BHR 16.8% | 0.05%, 0.26%, 0.00%, 0.00%, 0.20% |
| Bosporus | ARM 15.9%, KGZ 15.2%, MDA 12.7% | 7.27%, 15.21%, 3.86%, 8.05%, 9.75% |
| Suez | EGY 2.72%, MHL 1.41%, TKM 0.33% | 0.04%, 0.08%, 0.01%, 0.33%, 0.11% |
| Panama | PAN 4.20%, NIC 0.22%, SLV 0.14% | all ≤ 0.001% |
| Suez + Panama | PAN 4.20%, EGY 2.72%, MHL 1.43% | 0.04%, 0.08%, 0.01%, 0.33%, 0.11% |
| Hormuz + Bab-el-Mandeb | ARE 24.6%, KWT 16.9%, BHR 16.8% | 0.09%, 0.33%, 0.01%, 0.33%, 0.30% |

HS 71 (gold, precious stones, jewellery) is 4.9% of the kept demand value (0.735 tn USD on 0.58 Mt). It is 42% of Kyrgyzstan's sea-demand value, 49% of Armenia's and 20% of Uzbekistan's.

## 4.8 Sensitivity (24 runs, each with s and f re-fitted)

- Spearman ρ of the closure values against the base run is ≥ 0.964 in all 24 runs.
- The ranking is unchanged in 18 runs. In the other 6, Panama and Malacca (ranks 6 and 7) swap.
- The order of ranks 1–5 is the same in all 24 runs.
- Hormuz closure value: 314.68 bn (lost-trade factor ×0.5) to 992.27 bn (×1.5).
- Panama closure value: 4.64 bn (general-cargo Panama share ×0.5) to 8.94 bn (holding rate ×1.5).
- Re-fitted Panama friction: 0 USD/t (shipping cost ×0.5, capacity percentile 49.5) to 10.69 USD/t (shipping cost ×1.5).
- Europe–US run: 90.5 Mt (before scaling) moved off US_W.
  - With f re-fitted: f = 2.54 USD/t, Panama flow 320.6 Mt, Panama closure 6.09 bn.
  - With f fixed at 4.61: Panama flow 280.2 Mt, Panama closure 5.52 bn.

## Five findings

1. Closing Hormuz raises total cost by 652.37 bn per year. That is 2.7 times the next chokepoint (Bosporus, 246.16 bn) and 26 times Suez (24.96 bn). 1,459 Mt of trade goes unserved, 1,085 Mt of it energy.
2. In the 2024 Red Sea validation, the model gets the direction right at Suez (−70.4% vs observed −51.2%) and at the Cape of Good Hope (+59.5% vs +82.8%): mean absolute error 21.3 pp on these two. At Malacca it predicts −21.5% against an observed +22.4%.
3. In the 2026 Hormuz-only stage, the model predicts −16.2% at Suez and −3.4% at the Cape. Observed: −44.8% and +102.4%. In the same window, observed Bab-el-Mandeb tonnes were −50.5%, which this stage leaves uncapped.
4. Closing Suez raises the real resource cost by 33.91 bn. Shippers pay only 24.96 bn more, because 9.29 bn of Suez tolls is no longer paid to Egypt. Egypt bears 2.72% of its GDP, Panama 4.20% when Panama closes.
5. For Central Asia, the Bosporus closure is the costliest of the scenarios: Kyrgyzstan 15.21% of GDP, Uzbekistan 9.75%, Turkmenistan 8.05%, Kazakhstan 7.27%, Tajikistan 3.86%. Under every other scenario, each of the five is at most 0.33%.
