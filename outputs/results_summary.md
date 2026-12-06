# Results summary — after the Checkpoint 4d review (2026-12-06); the model is frozen

All money is in USD per year (2024 trade, BACI HS22 V202601). Tonnes are per year. Observed tonnes come from IMF PortWatch (data as of 2026-11-29). "2019–23" means the pre-crisis mean, 2019-01-01 to 2023-10-31; "Jan–Oct 2023" means 2023-01-01 to 2023-10-31. Tables are in `outputs/tables/` (columns: `docs/data_dictionary.md` §5–§7).

**Final figures and tables (Phase 6, `src/paper_assets.py`):** [closure_decomposition.png](figures/closure_decomposition.png), [incidence_top.png](figures/incidence_top.png), [model_s_validation.png](figures/model_s_validation.png), [central_asia.png](figures/central_asia.png); `tables/final_closures.csv` and `tables/final_validation.csv`. Everything is reproduced by `python run_all.py`.

Decided at the Checkpoint 4d review (2026-12-06):
- **Model F (fixed demand) is the main model.** Model S (supplier switching for crude oil) is a robustness check. Since the review it includes the ban on imports of Russian seaborne crude (EU, UK, US, Canada) and calibrated pair terms, so that its baseline reproduces the BACI 2024 crude pattern (Phase 4d section at the end).
- **Baseline unserved trade is a result:** Central Asian dry-bulk exports are gateway-capacity constrained at baseline. The result depends on the headroom assumption (see "Baseline unserved trade" below).
- **Southeast Asian straits** in validation B: a limitation; also compared with the Jan–Oct 2023 base (§4.2).
- **Atyrau–Samara = 0 with s = 1:** documented in the Phase 4c sensitivity.
- **Borderline results** are reported as they are, with the flag.
- **S5-worst is renamed** "S5-full (Hormuz and Bab-el-Mandeb fully closed, Bosporus open)", because it is not the worst case for Central Asia.
- Phases 3–4c were not re-run for the review except to rename S5-full: their numbers are unchanged.

Changes of the previous run (Phase 4c → 4d), decided at the Checkpoint 4c review:
- **Lost-trade penalty, all pairs: revealed-preference floor.** P = cost of the pair's cheapest route at baseline + 0.5 × value per tonne (before: 0.5 × value per tonne). A trade seen at baseline must be worth at least its delivery cost.
- **Holding cost on the rail legs** of the Central Asian gateways: TITR transit days where there are any (17, 9 and 9 days), otherwise km / 261.2 km per day. No holding cost on pipelines.
- **S5** (Phase 4c) now uses the observed 2026 caps of validation B, stage 2 (Hormuz −97.6%, Bab-el-Mandeb −66.5%, Bosporus −48.4%). The full closure is kept as **S5-full** (called S5-worst until the Checkpoint 4d review).
- **Sensitivity run with s = 1** for the trade of the inland nodes. BTC's shadow price with the Bosporus closed is reported as the value of the insurance that BTC gives Kazakhstan.
- `provisional` = False for Central Asia and Armenia in `incidence.csv`. The clipping of the index and the Central Asia–China/Russia land rule are approved.
- **New: Phase 4d**, supplier switching for crude oil (Model S), at the end of this file.

Still in force:
- Only crude oil may use the bypass pipelines.
- Continental Europe (EU, Moldova, Belarus, Western Balkans, Switzerland) is land trade, and so is the trade of the five Central Asian countries with China and Russia.
- The ±20% cap rule applies in the validations.
- The 50% classification rule with the borderline band 45–55% is used.
- The Drewry composite index is the general-cargo freight rate.

## Baseline and calibration (in-sample)

| Quantity | Value |
|---|---|
| Sea demand kept in the model (BACI, before scaling) | 10.15 bn t, 13.98 tn USD |
| of which energy (HS 27 except electricity) | 4.51 bn t (44.4%) |
| of which crude oil (HS 2709) | 1.75 bn t (17.2%) |
| of which Central Asia and Armenia (inland nodes) | 112.1 Mt (Kazakhstan's exports: 69.3 Mt liquid bulk, 18.5 Mt dry bulk, 3.5 Mt general cargo) |
| Scale factor s (Malacca + Suez + Panama: observed 3,858 Mt / modeled 3,058 Mt) | 1.2615 |
| Panama friction f (fitted so that baseline Panama flow ≈ observed 321.7 Mt) | 2.88 USD/t (modeled flow 323.0 Mt) |
| Total cost (LP objective) | 320.35 bn |
| Shipper cost (incl. tolls) / real resource cost (excl. tolls) | 318.90 bn / 306.57 bn (friction 0.93 bn, pipeline tariffs 1.08 bn) |
| Lost-trade penalty of the unserved tonnes | 1.45 bn |
| Toll revenue: Suez (Egypt) / Panama (Panama) | 8.60 bn / 3.72 bn |
| Toll revenue check, modeled / official (sanity check only) | Suez 1.08, Panama 1.11 |
| Canal authority cargo vs PortWatch tonnes | Suez 1,177 vs 1,001 Mt; Panama 290 vs 322 Mt |
| **Unserved trade** | **11.83 Mt** (value 1.01 bn USD); outside the Central Asian inland nodes **0.00 Mt** (before the floor: 21.27 Mt in all) |
| Binding constraints | no chokepoint, no bypass pipeline; gateways CPC (4.05 USD/t), Middle Corridor (70.53), Russian rail (63.61), Lianyungang (18.34), Iran (87.08); 248 of 1,357 Panama ship-size rows |
| Modeled vs observed tonnes, 9 rows (Southeast Asian straits combined) | Pearson r 0.977, Spearman ρ 0.933 |
| Modeled vs observed tonnes, 10 rows (single straits) | Pearson r 0.890, Spearman ρ 0.903 |
| Bosporus, modeled vs observed | 456.8 Mt vs 436.5 Mt (2019–23, ratio 1.05) and 433.4 Mt (2024, ratio 1.05) |
| Gibraltar, modeled vs observed baseline tonnes | 1,748.3 vs 1,275.6 Mt (ratio 1.37) |

**Baseline unserved trade with the penalty floor.**
- All 11.83 Mt is trade of the inland nodes: 11.80 Mt dry bulk and 0.02 Mt general cargo.
- 11.18 Mt of it is Kazakh dry-bulk exports, out of 23.33 Mt (scaled). The largest pairs are to the western Mediterranean (5.11 and 2.90 Mt), the eastern Mediterranean (1.46 Mt) and India (0.69 + 0.59 Mt).
- These tonnes are not shipped because every gateway they could use is full: Russian rail, the Middle Corridor, Lianyungang and Iran. The penalty floor does not change that.
- **Result (Checkpoint 4d review):** Central Asian dry-bulk exports are gateway-capacity constrained at baseline, consistent with the 2026 reports of Russian rail bottlenecks. The scaled run stays the main specification.
- The result depends on the headroom assumption. Sensitivity runs:
  - with s = 1 for the inland nodes' trade, 2.39 Mt stays unserved;
  - with gateway headroom ×2.0, 0.02 Mt;
  - with headroom ×1.0, 21.62 Mt.

Bypass pipelines at baseline (crude oil only; capacity = EIA total):

| Pipelines | Capacity | Used | Spare |
|---|---|---|---|
| Saudi East-West + UAE Abu Dhabi | 234.0 Mt | 96.0 Mt (41%) | 138.1 Mt |
| Goreh–Jask (Iran) | 14.9 Mt | 0 | 14.9 Mt |
| SUMED (Egypt) | 124.5 Mt | 119.6 Mt (96%) | 4.9 Mt |

## 4.1 Validation A — Red Sea crisis 2024 (out-of-sample)

Bab-el-Mandeb and Panama are capped at their observed 2024 change. The ±20% rule adds no other chokepoint.
- Relative caps (primary): 586.4 Mt and 273.0 Mt.
- Absolute caps (robustness): 424.1 Mt and 271.9 Mt.

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −51.2% | −60.2% | −59.8% | −54.5% |
| Bab-el-Mandeb (capped) | −58.4% | −66.0% | −58.4% | −69.9% |
| Cape of Good Hope | +82.8% | +73.0% | +42.5% | +51.0% |
| Panama (capped) | −15.5% | −14.2% | −15.5% | −15.8% |
| **Southeast Asian straits** | +21.1% | +4.3% | +0.5% | +0.5% |
| of which Malacca | +22.4% | +3.5% | −15.2% | −20.3% |
| of which Sunda + Lombok | +18.1% | +6.2% | +19.9% | +26.2% |

Fit on the three compared, uncapped rows (Suez, Cape, Southeast Asian straits), as mean absolute error and signs right:

| Caps | vs 2019–23 | vs Jan–Oct 2023 |
|---|---|---|
| Relative | 23.1 pp, signs 3 of 3 | 11.6 pp, 3 of 3 |
| Absolute | 18.5 pp, 3 of 3 | 10.5 pp, 3 of 3 |

| Caps | Δ total cost | Δ real resource cost | Suez tolls | Panama tolls | Lost-trade share |
|---|---|---|---|---|---|
| Relative | +6.62 bn | +12.34 bn | −5.14 bn | −0.58 bn | 0% |
| Absolute | +11.42 bn | +16.70 bn | −4.68 bn | −0.59 bn | 0% |

## 4.2 Validation B — 2026 (out-of-sample)

Both stages cap Hormuz and Bab-el-Mandeb at their observed change in the window. The ±20% rule adds nothing in stage 1 and adds the Bosporus in stage 2.

**Stage 1** (2026-03-02 to 07-19): Hormuz −92.6%, Bab-el-Mandeb −50.5%.

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −44.8% | −55.0% | −53.2% | −61.0% |
| Cape of Good Hope | +102.4% | +91.5% | +23.5% | +32.8% |
| Southeast Asian straits | +20.4% | +3.8% | −14.4% | −14.6% |

**Stage 2** (2026-07-20 to 11-29): Hormuz −97.6%, Bab-el-Mandeb −66.5%, Bosporus −48.4% (all capped).

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −40.0% | −51.1% | −62.6% | −67.9% |
| Cape of Good Hope | +82.4% | +72.6% | +30.7% | +36.6% |
| Southeast Asian straits | +19.1% | +2.6% | −16.7% | −17.0% |

Mean absolute error on the three compared rows:

| Stage | Relative caps, vs 2019–23 | Relative caps, vs Jan–Oct 2023 | Absolute caps, vs 2019–23 | Absolute caps, vs Jan–Oct 2023 |
|---|---|---|---|---|
| Stage 1 | 40.7 pp | 29.3 pp | 40.3 pp | 27.7 pp |
| Stage 2 | 36.7 pp | 24.2 pp | 36.6 pp | 24.1 pp |

Signs are right on 2 of 3 rows in every case; the Southeast Asian straits row has the wrong sign.

**Southeast Asian straits (limitation, Checkpoint 4d review).** Against the Jan–Oct 2023 base the observed rise is small (+3.8% in stage 1, +2.6% in stage 2), but the model still gives a fall (−14.4%, −16.7%). Model S (supplier switching for crude oil) does not fix the sign (−11.6%, −14.7%). Two likely causes:
- re-sourcing of LNG and refined products after the Gulf closures: Asian importers may buy them from the Atlantic, through the straits; only crude oil can switch suppliers in the model;
- trade growth since 2019–23: demand is BACI 2024, but the observed change is against the 2019–23 mean.

| Stage, relative caps | Δ total cost | Lost trade | Unserved | of which energy | Lost-trade share |
|---|---|---|---|---|---|
| Stage 1 | +350.61 bn (absolute caps: +375.11 bn) | 362.73 bn | 1,215.2 Mt (693.43 bn USD) | 921.4 Mt (559.00 bn USD) | 97.8% (absolute: 96.8%) |
| Stage 2 | +481.39 bn (absolute caps: +497.67 bn) | 493.79 bn | 1,469.9 Mt (945.30 bn USD) | 954.2 Mt (564.35 bn USD) | 97.4% (absolute: 96.6%) |

## 4.3 Closure value and 4.5 combined scenarios

Δ social cost = real resource cost + lost trade (tolls excluded) = rerouting + net lost trade, where net lost trade = lost trade + saved shipping. The substitutability index is the lost-trade share: net lost trade / Δ social cost. Non-substitutable when it is above 50%. Borderline when it is between 45% and 55%: no closure or combined scenario is borderline, and no index had to be clipped.

| Rank | Closed | Δ total | Δ social | Rerouting | Lost trade | Saved shipping | Net lost trade | Lost-trade share | Class | Unserved (Mt) | Still served (Mt of its trade) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Hormuz | 578.84 bn | 579.93 bn | 1.33 bn | 599.75 bn | −21.15 bn | 578.60 bn | 100% | non-substitutable | 1,324.4 | 240.7 of 1,467.8 |
| 2 | Bosporus | 166.73 bn | 167.78 bn | 3.56 bn | 171.67 bn | −7.45 bn | 164.22 bn | 98% | non-substitutable | 438.4 | 38.2 of 456.8 |
| 3 | Gibraltar | 57.44 bn | 57.07 bn | 47.12 bn | 12.05 bn | −2.11 bn | 9.94 bn | 17% | substitutable | 169.0 | 1,609.0 of 1,748.3 |
| 4 | Bab-el-Mandeb | 31.37 bn | 37.70 bn | 37.70 bn | 0.01 bn | −0.01 bn | 0 | 0% | substitutable | 11.9 | all |
| 5 | Suez | 25.69 bn | 33.72 bn | 33.72 bn | 0.01 bn | −0.01 bn | 0 | 0% | substitutable | 11.9 | all |
| 6 | Panama | 8.48 bn | 11.54 bn | 11.54 bn | 0.01 bn | −0.01 bn | 0 | 0% | substitutable | 11.8 | 322.9 of 323.0 |
| 7 | Malacca | 6.69 bn | 6.95 bn | 6.95 bn | 0 | 0 | 0 | 0% | substitutable | 11.8 | all |
| — | Hormuz + Bab-el-Mandeb | 606.63 bn | 613.60 bn | 35.01 bn | 599.80 bn | −21.21 bn | 578.59 bn | 94% | non-substitutable | 1,324.4 | 1,488.2 of 2,708.6 |
| — | Suez + Panama | 35.91 bn | 48.23 bn | 48.23 bn | 0.01 bn | −0.01 bn | 0 | 0% | substitutable | 11.9 | all |

(11.8 Mt is unserved already at baseline.) Against Phase 4c (before the penalty floor and the land holding cost):
- Hormuz 556.98 → 578.84 bn;
- Bosporus 158.49 → 166.73 bn;
- Gibraltar 55.24 → 57.44 bn;
- Bab-el-Mandeb, Suez, Panama and Malacca unchanged (Bab-el-Mandeb 31.38 → 31.37 bn).

Same ranking and same classes.

Robustness note, the earlier log rule (USD per tonne). It gives the same class in all nine scenarios:

| Closed | Average shadow price (Δ total / baseline tonnes) | Rerouting premium | Lost-trade penalty | Class (log rule) |
|---|---|---|---|---|
| Hormuz | 394.36 | 5.50 | 446.23 | non-substitutable |
| Bosporus | 365.03 | 92.97 | 445.35 | non-substitutable |
| Gibraltar | 32.85 | 29.58 | 1,431.20 | substitutable |
| Bab-el-Mandeb | 22.25 | 22.26 | 1,688.47 | substitutable |
| Suez | 20.28 | 20.28 | 1,839.23 | substitutable |
| Panama | 26.25 | 26.25 | 2,453.55 | substitutable |
| Malacca | 2.95 | 2.95 | 1,125.59 | substitutable |
| Hormuz + Bab-el-Mandeb | 223.97 | 19.57 | 1,066.62 | non-substitutable |
| Suez + Panama | 22.59 | 22.59 | 1,963.05 | substitutable |

Bypass pipeline use when a chokepoint is closed (Mt/yr; capacity 234.0 / 14.9 / 124.5):

| Closed | East-West + Abu Dhabi | Goreh–Jask | SUMED |
|---|---|---|---|
| none (baseline) | 96.0 | 0 | 119.6 |
| Hormuz | 234.0 (full) | 14.9 (full) | 41.8 |
| Bab-el-Mandeb | 96.0 | 0 | 124.5 (full) |
| Gibraltar | 33.3 | 0 | 124.5 (full) |
| Bosporus | 93.6 | 0 | 116.9 |
| Hormuz + Bab-el-Mandeb | 234.0 (full) | 14.9 (full) | 124.5 (full) |

The Suez closure lowers Egypt's toll revenue by 8.60 bn. The Panama closure lowers Panama's by 3.72 bn.

## 4.4 Value curves (shadow price, USD per tonne of capacity)

No step is borderline. One step is clipped: the Bosporus at 60% of its capacity, where Δ total is only 0.005 bn.

| Chokepoint | Binds from (share of capacity) | at 80% | at 50% | at 20% | Lost-trade share at 50% |
|---|---|---|---|---|---|
| Hormuz | 70% | 0 | 282.63 | 311.48 | 98% |
| Bosporus | 60% | 0 | 80.74 | 286.54 | 89% |
| Gibraltar | 90% | 3.85 | 20.97 | 35.38 | 0% |
| Bab-el-Mandeb | 90% | 2.29 | 10.06 | 36.21 | 0% |
| Suez | 80% | 1.33 | 8.36 | 36.01 | 0% |
| Panama | 70% | 0 | 7.54 | 41.06 | 0% |
| Malacca | 60% | 0 | 1.43 | 2.10 | 0% |

## 4.6 Country incidence (cost / GDP)

Central Asia and Armenia are no longer provisional (`provisional` = False for every country).

| Scenario | Top 3 countries | Top Central Asian / Armenian country (rank) |
|---|---|---|
| Hormuz | ARE 18.64%, BHR 18.50%, IRQ 16.73% | TKM 0.10% (107) |
| Bosporus | UKR 12.56%, GEO 7.54%, BGR 7.14% | KAZ 1.94% (6); TKM 0.24%, ARM 0.19% |
| Gibraltar | MAR 1.25%, LBY 0.94%, LBR 0.81% | ARM 0.08% (66) |
| Bab-el-Mandeb | MHL 2.07%, EGY 2.05%, ERI 1.06% | ARM 0.07% (41) |
| Suez | EGY 2.55%, MHL 1.66%, MLT 0.29% | ARM 0.07% (34) |
| Panama | PAN 4.25%, NIC 0.25%, SLV 0.17% | 0.00% |
| Malacca | EGY 0.17%, OMN 0.09%, DJI 0.06% | ARM 0.01% (53) |
| Hormuz + Bab-el-Mandeb | ARE 18.55%, BHR 18.50%, IRQ 16.72% | TKM 0.12% (109) |
| Suez + Panama | PAN 4.25%, EGY 2.56%, MHL 1.70% | ARM 0.07% (50) |

Bosporus: Moldova is fourth (6.32%), Romania fifth (4.41%), Kazakhstan sixth (1.94%). A Suez closure costs Egypt 9.33 bn, of which 8.60 bn is toll revenue. A Panama closure costs Panama 3.85 bn, of which 3.72 bn is toll revenue.

## 4.8 Sensitivity

35 runs besides the base run. Each run re-fits s and f (except the Europe–US run with f fixed) and redoes the 7 closures. The run times in `sensitivity.csv` add up to 1,131 s.

**Ranking**
- Spearman ρ of the closure values against the base run is ≥ 0.964 in all 35 runs.
- The ranking is unchanged in 33 runs. In the other 2, Panama and Malacca (ranks 6 and 7) swap: liquid-bulk shipping cost high, and general-cargo Panama share ×0.5.
- The order of ranks 1–5 is the same in all 35 runs.

**Class, borderline and clipping**
- The class is the same as in the base run in 33 of 35 runs. The exceptions:
  - shipping cost ×0.5 (all classes): Gibraltar becomes non-substitutable (51%, borderline);
  - capacity percentile 49.5: Gibraltar (69.6%) and Bab-el-Mandeb (54.0%, borderline) become non-substitutable.
- Borderline closures (share 45–55%): 2 of 252, the two named above.
- Index clipped to [0, 1]: 0 of 252.
- Robustness note: the old log rule gives a different class in 3 of 252 closures (shipping cost ×0.5 / Gibraltar; capacity percentile 49.5 / Gibraltar and Bab-el-Mandeb).

**Lost-trade share**
- Hormuz 99.6–100% and Bosporus 97.6–98.9% in every run.
- Gibraltar 0–69.6%.
- Bab-el-Mandeb 0–54.0%.
- Suez 0–17.8% (capacity percentile 49.5).
- Panama and Malacca 0%.

**Closure values (bn USD/yr)**
- The Bosporus closure value ranges from 84.16 bn (lost-trade factor 0.25) to 329.42 bn (lost-trade factor 1.0).

| Hormuz closure value | |
|---|---|
| Lost-trade factor 0.25 / 0.5 (base) / 0.75 / 1.0 | 290.12 / 578.84 / 867.57 / 1,156.33 bn |
| Pipeline capacity ×0.5 / no pipelines | 606.43 / 634.61 bn |
| Pipeline tariff ×0.5 / ×1.5 | 578.23 / 579.45 bn |

Freight rate of one class at ×0.5 / ×1.5 of its central value (closure values, bn USD/yr; base Hormuz 578.84, Suez 25.69, Panama 8.48):

| Class | Hormuz | Suez | Panama |
|---|---|---|---|
| Liquid bulk ×0.5 / ×1.5 | 621.34 / 561.17 | 25.55 / 26.94 | 9.16 / 7.69 |
| Dry bulk ×0.5 / ×1.5 | 616.67 / 540.14 | 25.42 / 26.18 | 9.12 / 7.30 |
| General cargo ×0.5 / ×1.5 | 580.04 / 577.37 | 18.35 / 32.93 | 5.69 / 11.30 |

**Baseline of each run**
- Baseline unserved trade ranges from 7.73 Mt (shipping cost ×1.5) to 50.83 Mt (capacity percentile 49.5, where Hormuz, Bab-el-Mandeb, Gibraltar and Panama bind at baseline). It is 21.83 Mt with shipping cost ×0.5 (s = 1.44 scales up Central Asian trade, which meets the same gateway capacities).
- Pipelines at baseline change with the parameters:
  - East-West + Abu Dhabi carries 96.0 Mt at base. It carries 0 Mt with the pipeline tariff ×1.5, the shipping cost ×0.5 or the liquid-bulk shipping cost ×0.5, and 234.0 Mt (full) at capacity percentile 49.5.
  - SUMED carries 119.6 Mt at base. It is full with shipping cost ×0.5 (all classes, liquid bulk or dry bulk), and 62.2 Mt (full) with pipeline capacity ×0.5.
- Panama:
  - The Panama closure value ranges from 4.89 bn (general-cargo Panama share ×0.5) to 11.30 bn (general-cargo shipping cost ×1.5).
  - The re-fitted Panama friction ranges from 0 USD/t (shipping cost ×0.5, capacity percentile 49.5) to 8.91 USD/t (liquid-bulk shipping cost high).
- Europe–US run: 89.6 Mt (before scaling) moved off US_W.
  - With f re-fitted: f = 1.95 USD/t, Panama flow 321.8 Mt, Panama closure 7.14 bn (base 8.48 bn).
  - With f fixed at 2.88: Panama flow 300.6 Mt, Panama closure 6.90 bn.

## Phase 4c — Central Asian gateways (docs/central_asia_gateways.md)

All changes are against S1 (current capacities). S6.x = scenario x with the policy capacities: Middle Corridor 10 Mt, Kazakh BTC 7 Mt.

### Validation: baseline gateway flows vs observed 2025 (gateways doc §2.6)

Modeled flows are scaled by s = 1.2615; "unscaled" = modeled / s (BACI tonnes). The last column is the sensitivity run with s = 1 for the inland nodes' trade (`ca_gateway_validation_s1.csv`).

| Gateway | Observed 2025 (Mt) | Modeled (Mt) | Unscaled (Mt) | Modeled / observed | Capacity (Mt) | Shadow price (USD/t) | Rank observed / modeled | Run with s = 1 (Mt) |
|---|---|---|---|---|---|---|---|---|
| CPC, Kazakh oil | 64.80 | 72.50 | 57.47 | 1.12 | 72.50 | 4.05 | 1 / 1 | 65.05 |
| Russian rail, Kazakh exports | 21.50 | 15.99 | 12.68 | 0.74 | 25.80 (all countries) | 63.61 | 2 / 2 | 19.32 |
| Atyrau–Samara, Kazakh oil | 9.20 | 9.56 | 7.58 | 1.04 | 17.43 | 0 | 3 / 3 | 0 |
| Lianyungang | 5.16 | 7.74 | 6.14 | 1.50 | 7.74 | 18.34 | 4 / 4 | 5.28 |
| Iran (Kazakhstan 3.5 + Uzbekistan 1.5) | 5.00 | 7.50 | 5.95 | 1.50 | 7.50 | 87.08 | 5 / 5 | 7.50 |
| Middle Corridor (TITR), total | 4.12 | 4.50 | 3.57 | 1.09 | 4.50 | 70.53 | 6 / 6 | 4.50 |
| BTC, Kazakh oil | 1.26 | 0 | 0 | 0 | 2.20 | 0 | 7 / 7 | 0 |
| Kazakh oil, three pipelines | 75.26 | 82.06 | 65.05 | 1.09 | — | — | — | 65.05 |
| **Russian ports, Kazakh coal** (model: all dry bulk) | **11.70** | **7.68** | 6.09 | 0.66 | — | — | — | **13.07** |
| Iran, Kazakhstan / Uzbekistan | 3.50 / 1.50 | 0.58 / 2.31 | — | 0.17 / 1.54 | — | — | — | 1.01 / 2.40 |

- All seven gateway rows come in the observed order.
- Kazakh coal via Russian ports: 7.68 Mt modeled against 11.7 Mt observed (Phase 4c, before the penalty floor: 6.08 Mt). With s = 1 for the inland nodes' trade: 13.07 Mt.
- The model sends no Kazakh oil through BTC, which costs more than CPC and Atyrau–Samara.
- The observed Middle Corridor and Lianyungang volumes include transit cargo of other countries.

**BTC as insurance.** Kazakhstan ships oil through BTC (1.26 Mt in 2025) although it costs more than CPC, to diversify its export routes. The model, which minimises cost, sends nothing through BTC at baseline. BTC's shadow price is:
- 320.16 USD per tonne of yearly capacity with the Bosporus closed (S2): what one more tonne of BTC capacity would save then, i.e. the value of that insurance;
- 277.72 USD/t at the policy capacity of 7 Mt (S6.2);
- 130.39 USD/t in S5 (Bosporus capped at −48.4%).

### Scenarios — world and Central Asia (5 countries)

S5 caps (from the S1 flows): Hormuz 34.9 Mt (−97.6%), Bab-el-Mandeb 472.4 Mt (−66.5%), Bosporus 235.6 Mt (−48.4%).

| Scenario | Δ total (world) | Δ social (world) | Lost-trade share (world) | Central Asia cost | % of GDP |
|---|---|---|---|---|---|
| S2 Bosporus closed | 166.73 bn | 167.78 bn | 98% | 6.33 bn | 1.17% |
| S3 Russian rail restricted (dry bulk −97%) | 0.46 bn | 0.46 bn | 46% (borderline) | 0.23 bn | 0.042% |
| S4 Hormuz closed | 578.84 bn | 579.93 bn | 100% | 0.27 bn | 0.049% |
| S5 Hormuz, Bab-el-Mandeb (and Bosporus) at observed 2026 levels + Russian rail restricted | 482.12 bn | 487.12 bn | 97% | 1.18 bn | 0.217% |
| S5-full (Hormuz and Bab-el-Mandeb fully closed, Bosporus open) + Russian rail restricted | 607.13 bn | 614.09 bn | 94% | 0.55 bn | 0.102% |
| S6.1 policy, no shock | −0.31 bn | −0.31 bn | — | −0.15 bn | −0.028% |
| S6.2 policy + Bosporus closed | 164.45 bn | 165.49 bn | 98% | 5.19 bn | 0.955% |
| S6.3 policy + Russian rail restricted | 0.16 bn | 0.16 bn | 0% (clipped) | 0.08 bn | 0.015% |
| S6.4 policy + Hormuz closed | 578.43 bn | 579.52 bn | 100% | 0.06 bn | 0.012% |
| S6.5 policy + S5 | 481.01 bn | 486.00 bn | 97% | 0.95 bn | 0.174% |
| S6.5-full policy + S5-full | 606.68 bn | 613.64 bn | 94% | 0.33 bn | 0.061% |

- S3 is borderline (index 0.458).
- S6.3 is clipped: net lost trade −0.18 bn, because the policy capacity lets trade through that was unserved at baseline.
- S6.1: the policy capacities alone lower baseline unserved trade from 11.83 to 6.33 Mt.

**Check (gateways doc §2.5, item 4):** with Hormuz closed or capped (S4, S5, S5-full), the Iranian gateway carries 0 Mt to or from regions outside the Gulf, against 6.01 Mt at baseline. All 2,023 such routes cross Hormuz. Only trade with the Gulf region itself (2.79 Mt) still uses Bandar Abbas.

### Flows by gateway (Mt/yr, both directions)

| Gateway | S1 | S2 | S3 | S4 | S5 | S5-full | S6.1 | S6.2 | S6.3 | S6.4 | S6.5 | S6.5-full |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G_CPC | 72.50 | 8.15 | 72.50 | 72.50 | 62.42 | 72.50 | 72.50 | 8.15 | 72.50 | 72.50 | 57.62 | 72.50 |
| G_RU_BALTIC (rail + Atyrau–Samara) | 17.37 | 41.64 | 13.41 | 13.81 | 37.83 | 13.23 | 17.29 | 41.48 | 13.41 | 17.43 | 34.53 | 13.39 |
| G_RU_BLACK | 17.99 | 1.58 | 18.28 | 21.54 | 1.39 | 18.89 | 18.08 | 1.75 | 17.83 | 17.92 | 1.39 | 17.77 |
| G_MC_POTI | 4.50 | 0.36 | 4.50 | 4.50 | 0.59 | 4.50 | 10.00 | 0.36 | 10.00 | 10.00 | 1.00 | 10.00 |
| G_MC_TURKEY | 0 | 4.14 | 0 | 0 | 3.91 | 0 | 0 | 9.64 | 0 | 0 | 9.00 | 0 |
| G_BTC | 0 | 2.20 | 0 | 0 | 2.20 | 0 | 0 | 7.00 | 0 | 0 | 7.00 | 0 |
| G_CN_LYG | 7.74 | 7.74 | 7.74 | 7.74 | 7.74 | 7.74 | 7.74 | 7.74 | 7.74 | 7.74 | 7.74 | 7.74 |
| G_IR_BND | 7.50 | 7.50 | 7.50 | 2.79 | 2.79 | 2.79 | 7.50 | 7.50 | 7.50 | 2.79 | 2.79 | 2.79 |
| G_GE_POTI (Armenia) | 1.99 | 0.18 | 1.99 | 1.91 | 1.90 | 1.91 | 1.99 | 0.18 | 1.99 | 1.91 | 1.90 | 1.91 |

### Gateway shadow prices (USD per tonne of yearly capacity)

| Row | S1 | S2 | S3 | S4 | S5 | S5-full | S6.1 | S6.2 | S6.3 | S6.4 | S6.5 | S6.5-full |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gw_cpc | 4.05 | 0 | 4.05 | 4.05 | 0 | 4.05 | 4.05 | 0 | 4.05 | 4.05 | 0 | 4.05 |
| gw_btc | 0 | 320.16 | 0 | 0 | 130.39 | 0 | 0 | 277.72 | 0 | 0 | 130.39 | 0 |
| gw_titr (Middle Corridor) | 70.53 | 155.78 | 56.09 | 87.83 | 97.96 | 95.60 | 48.09 | 113.35 | 50.63 | 62.99 | 71.65 | 55.71 |
| gw_atyrau_samara | 0 | 308.12 | 0 | 0 | 132.30 | 0 | 0 | 266.01 | 0 | 0 | 132.30 | 0 |
| gw_ru_rail | 63.61 | 132.71 | 0 | 75.36 | 0 | 0 | 43.99 | 90.60 | 0 | 56.99 | 0 | 0 |
| gw_ru_rail_dry (restriction) | — | — | 65.10 | — | 116.97 | 100.70 | — | — | 59.64 | — | 90.66 | 64.73 |
| gw_cn_lyg | 18.34 | 92.34 | 7.57 | 26.80 | 57.60 | 41.33 | 0.74 | 59.54 | 2.84 | 9.28 | 31.29 | 6.74 |
| gw_ir | 87.08 | 185.23 | 50.60 | 0 | 0 | 0 | 65.34 | 152.43 | 46.99 | 0 | 0 | 0 |

The Middle Corridor and Lianyungang bind in every scenario. With the penalty floor and the land holding cost, the gateway shadow prices at S1 are higher than in Phase 4c (Middle Corridor 5.83 → 70.53 USD/t; Iran 23.49 → 87.08).

### Central Asia's cost by country (% of GDP)

| Country | S2 | S3 | S4 | S5 | S5-full | S6.2 | S6.3 | S6.4 | S6.5 | S6.5-full |
|---|---|---|---|---|---|---|---|---|---|---|
| Kazakhstan | 1.938 | 0.057 | 0.040 | 0.184 | 0.092 | 1.620 | 0.012 | −0.006 | 0.168 | 0.058 |
| Uzbekistan | 0.162 | −0.003 | 0.047 | 0.155 | 0.095 | 0.075 | −0.009 | 0.016 | 0.141 | 0.034 |
| Kyrgyzstan | 0.123 | 0.010 | 0.086 | 0.219 | 0.141 | 0.090 | 0.000 | 0.064 | 0.183 | 0.028 |
| Tajikistan | 0.055 | −0.023 | 0.023 | 0.098 | 0.047 | 0.048 | −0.023 | −0.000 | 0.080 | 0.011 |
| Turkmenistan | 0.238 | 0.127 | 0.100 | 0.639 | 0.188 | 0.178 | 0.126 | 0.088 | 0.341 | 0.188 |
| Armenia | 0.186 | 0.000 | 0.005 | 0.018 | 0.080 | 0.186 | 0.000 | 0.005 | 0.018 | 0.080 |
| Central Asia (5) | 1.165 | 0.042 | 0.049 | 0.217 | 0.102 | 0.955 | 0.015 | 0.012 | 0.174 | 0.061 |

Split into rerouting and net lost trade (% of GDP):

| Country | S2 rerouting | S2 net lost trade | S2 unserved (Mt) | S5 rerouting | S5 net lost trade | S5-full rerouting | S5-full net lost trade |
|---|---|---|---|---|---|---|---|
| Kazakhstan | 0.537 | 1.401 | 50.6 | 0.110 | 0.074 | 0.021 | 0.071 |
| Uzbekistan | 0.035 | 0.127 | 3.4 | 0.123 | 0.032 | 0.063 | 0.032 |
| Kyrgyzstan | 0.024 | 0.099 | 0.6 | 0.129 | 0.090 | 0.050 | 0.090 |
| Tajikistan | 0.031 | 0.024 | 0.1 | 0.079 | 0.018 | 0.029 | 0.018 |
| Turkmenistan | 0.033 | 0.205 | 1.4 | 0.561 | 0.077 | 0.188 | 0.000 |
| Armenia | 0.179 | 0.007 | 0.0 | 0.016 | 0.002 | 0.080 | 0.000 |
| Central Asia (5) | 0.317 | 0.848 | 56.1 | 0.155 | 0.062 | 0.049 | 0.053 |

In USD:
- The Bosporus closure costs Central Asia 6.33 bn, of which Kazakhstan 5.94 bn. With the policy capacities it costs 5.19 bn, so the policy saves 1.14 bn.
- S5 costs Central Asia 1.18 bn (0.95 bn with the policy). S5-full costs 0.55 bn (0.33 bn with the policy).
- S5 costs Central Asia more than S5-full, so S5-full is not the worst case for Central Asia. In S5 the Bosporus is capped at −48.4%, and Kazakh CPC oil falls from 72.5 to 62.4 Mt.

### Binding gateway per country

The gateway row with the largest tonnes × shadow price on the country's cheapest routes ("none" = no gateway row binds):

| Country | S1 | S2 | S3 | S4 | S5 | S5-full | S6.1 | S6.2 | S6.3 | S6.4 | S6.5 | S6.5-full |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kazakhstan | Russian rail | Russian rail | CPC | Russian rail | Atyrau–Samara | Lianyungang | Russian rail | Atyrau–Samara | Middle Corridor | Russian rail | Atyrau–Samara | Middle Corridor |
| Uzbekistan | Russian rail | Lianyungang | Iran | Russian rail | Middle Corridor | Middle Corridor | Middle Corridor | Russian rail | Iran | Middle Corridor | Middle Corridor | Middle Corridor |
| Kyrgyzstan | Russian rail | Russian rail | Middle Corridor | Russian rail | Middle Corridor | Middle Corridor | Russian rail | Iran | Middle Corridor | Middle Corridor | Middle Corridor | Middle Corridor |
| Tajikistan | Middle Corridor | Middle Corridor | Iran | Russian rail | Middle Corridor | Middle Corridor | Middle Corridor | Middle Corridor | Iran | Middle Corridor | Middle Corridor | Middle Corridor |
| Turkmenistan | Iran | Iran | Iran | Middle Corridor | Middle Corridor | Middle Corridor | Iran | Iran | Iran | Middle Corridor | Middle Corridor | Middle Corridor |
| Armenia | none | Iran | none | none | none | none | none | Iran | none | none | none | none |

Largest binding non-gateway row: in S5 and S6.5, the Bosporus for Kazakhstan and Armenia, and Bab-el-Mandeb for Uzbekistan, Kyrgyzstan, Tajikistan and Turkmenistan. In the other scenarios no chokepoint or bypass pipeline binds on their cheapest routes.

### Sensitivity (12 runs; Panama friction kept, s re-fitted)

Runs:
- headroom ×1.0 / 1.5 / 2.0;
- circuity 1.1 / 1.4;
- Atyrau–Samara ×0.7 / 1.3;
- pipeline tariff 11,300 KZT;
- general-cargo rail rate from container prices (0.0524 and 0.0443 USD/t-km);
- port handling at Ust-Luga only;
- **new:** s = 1 for the inland nodes' trade (other pairs keep s = 1.2615).

| Result | Central | Range | Run with s = 1 |
|---|---|---|---|
| Central Asia cost, Bosporus closed (S2) | 1.17% of GDP | 0.76% (s = 1) to 1.31% (Atyrau–Samara ×0.7) | 0.76% |
| Kazakhstan, S2 | 1.94% | 1.29% (s = 1) to 2.20% (Atyrau–Samara ×0.7) | 1.29% |
| Central Asia, S5 | 0.217% | 0.177% (headroom ×1.0) to 0.237% (headroom ×1.5) | 0.20% |
| Central Asia, S5-full | 0.102% | 0.065% (headroom ×1.0) to 0.130% (headroom ×2.0) | 0.10% |
| Middle Corridor shadow price, S1 | 70.53 USD/t | 4.14 (headroom ×2.0) to 109.43 (headroom ×1.0) | 39.61 |
| Middle Corridor shadow price, S2 | 155.78 USD/t | 70.18 (headroom ×2.0) to 173.80 (pipeline tariff; Ust-Luga handling) | 98.84 |
| BTC shadow price, S2 (insurance value) | 320.16 USD/t | 234.56 (headroom ×2.0) to 321.31 (circuity 1.1) | 263.22 |
| Central Asia, S6.2 (policy + Bosporus) | 0.95% | 0.61% (s = 1) to 1.10% (Atyrau–Samara ×0.7) | 0.61% |

**Atyrau–Samara carries 0 Mt in the run with s = 1** (Checkpoint 4d review, item 4). Without the scale factor, BACI 2024 Kazakh crude is 65.05 Mt. That is below the observed 2025 total of the three pipelines (75.26 Mt) and below CPC's capacity (72.5 Mt), so CPC alone carries it. In the scaled main run Kazakh crude is 82.1 Mt, and Atyrau–Samara carries 9.56 Mt.
| World unserved trade at S1 | 11.83 Mt | 0.02 (headroom ×2.0) to 21.62 (headroom ×1.0) | 2.39 |

## Phase 4d — Supplier switching for crude oil (Model S, robustness check)

**Model F (fixed demand) is the main model; Model S is a robustness check** (Checkpoint 4d review).

Model S lets every crude importer buy from any exporter, on the existing routes. Each exporter sells at most its baseline exports. Tonnes up to the baseline bilateral volume pay nothing extra; new or expanded relationships pay δ = 9.47 USD/t:
- δ = the mean of the 12 monthly |Brent − Dubai| spreads of 2024, 1.292 USD/bbl, × 7.33 bbl/t;
- source: World Bank Pink Sheet, updated 2 December 2026;
- for comparison, |annual mean Brent − annual mean Dubai| = 1.042 USD/bbl = 7.64 USD/t.

Added at the Checkpoint 4d review:
- **(c) Ban on imports of Russian seaborne crude.** EU27, United Kingdom, United States and Canada may not start or expand buying Russian crude (no e-copy). Legal sources and start dates:
  - EU: Council Regulation (EU) 2022/879 of 3 June 2022, Art. 3m, from 5 December 2022 (pipeline crude exempt);
  - UK: the ban was inserted by SI 2022/850 (Amendment No. 14), and SI 2022/1122 (Amendment No. 16) brought its start date forward to 5 December 2022 (both verified by the human);
  - US: Executive Order 14066 of 8 March 2022, 87 FR 13625, 10 March 2022 (verified by the human);
  - Canada: SOR/2022-52, in force 10 March 2022.
  - Japan is not included (no legal ban).
  - The ban follows the country of origin. Kazakh crude shipped through the CPC pipeline and loaded at Novorossiysk is not banned in the model. In the model it belongs to the supply unit INL_KAZ, which is never banned: it keeps its CPC routes to the banning importers, with room to expand (BACI 2024, scaled: 30.8 Mt to MED_W:ban, 24.2 Mt to EU_N:ban, 8.2 Mt to BLACK:ban, 7.2 Mt to MED_E:ban). Test: `test_sanctions_spare_kazakh_cpc_crude` in tests/test_model.py. Legal treatment of CPC crude:
    - US: not banned. OFAC FAQ 1020 (March 2022) treats Kazakh-origin CPC crude as not covered by E.O. 14066.
    - EU: not banned (verified by the human). Art. 3m(3)(c) of Regulation 833/2014 exempts crude of third-country origin and non-Russian ownership that is only loaded in or transits Russia; the Commission FAQ on Art. 3m (as of 2 August 2023) names Kazakhstan. The owner condition is not modeled.
    - UK: uncertain. Reg. 46Z4 bans oil "consigned from Russia", which on its face covers CPC loadings. Argus (22 May 2025) reported a proposal to exempt CPC Blend with at most 15% Russian content. General Licence INT/2026/9247168 (19 March 2026 to 18 March 2028) covers dealings with Transneft under the financial sanctions, not the import ban. The volumes are small: about 24,000 b/d in early 2025 (Argus); Kazakh crude to the UK in BACI 2024 is 0.39 Mt (0.50 Mt scaled, 0.6% of Kazakh crude exports). The model keeps the origin rule for the UK.
  - What BACI 2024 still records stays possible (b-copy ≤ BACI): 16.03 Mt scaled, mostly Druzhba pipeline crude to Hungary, Slovakia and the Czech Republic.
- **(b) Calibrated pair terms** t_ij: the smallest adjustments (minimum Σ|t|) that make the BACI 2024 crude pattern optimal at baseline (inverse optimization; docs/model.md §3.3). δ still applies only to new or expanded flows. The terms are fitted at baseline and kept fixed in every scenario.

Below, **S0** = Model S with the ban but without the terms, and **S** = with both. Model F = the fixed-demand model above. All models use s = 1.2615 and f = 2.88 USD/t.

Size: crude oil 2,207.3 Mt (scaled). 32 exporter units (Russia's crude split off) and 37 importer units (banning countries split off); 461 baseline unit pairs, 1,123 unit pairs with routes, 12,865 crude paths.

### Baseline check: Model S vs the BACI bilateral crude pattern

| Run | Crude that changes supplier at baseline | Share | Largest pair deviation | Pairs changed | New pairs used | Banned pairs used | Baseline cost (Model F: 320.35 bn) |
|---|---|---|---|---|---|---|---|
| S0 (ban, no terms) | 414.6 Mt | 18.8% | 38.67 Mt | 206 of 461 | 13 | 13.0 Mt | 317.10 bn |
| **S (ban + terms)** | **0 Mt** | 0% | 0 Mt | 0 | 0 | 16.03 Mt (= BACI) | 323.26 bn |

With the terms, Model S reproduces the BACI pattern exactly. Its baseline cost is 2.91 bn above Model F's, because the terms count as a real cost.

Largest changes in S0 (Mt/yr; banning units marked ":ban"):

| Exporter → importer | BACI | S0 | Change |
|---|---|---|---|
| GULF → IN_W | 75.60 | 114.27 | +38.67 |
| US_G → US_E:ban | 0.02 | 33.29 | +33.27 |
| US_W → KR | 4.60 | 33.36 | +28.76 |
| GULF → SEA | 80.65 | 107.69 | +27.04 |
| GULF → EU_N:ban | 25.21 | 0 | −25.21 |
| US_E → EU_N:ban | 20.41 | 45.37 | +24.97 |
| CARIB → US_G:ban | 12.21 | 36.84 | +24.63 |
| GULF → IN_E | 59.29 | 83.10 | +23.81 |
| US_G → EU_N:ban | 62.88 | 85.48 | +22.61 |
| US_G → KR | 19.18 | 0 | −19.18 |

Before the ban, the largest change was Russian Baltic crude into northern Europe (+64.9 Mt); the ban removes it.

Baseline flows (`switching_baseline_flows.csv`): Model S gives exactly Model F's flows. S0 moves crude away from the bypass pipelines (East-West + Abu Dhabi 96.0 → 3.1 Mt, SUMED 119.6 → 17.1 Mt) and sends 6.3% more through Hormuz.

**Fitted terms** (`switching_calibration.csv`, `switching_calibration_summary.csv`; USD per tonne):

| Measure | Value |
|---|---|
| Unit pairs with routes | 1,123 |
| Nonzero terms (\|t\| > 0.005) | 274: 239 on baseline pairs, 35 on new pairs |
| Baseline tonnes on pairs with a nonzero term | 1,102.9 Mt (50% of crude) |
| Σ\|t\| | 2,640 |
| Tonne-weighted mean \|t\|, baseline pairs | 2.55 |
| Nonzero terms: 10th percentile / median / 90th percentile | −15.2 / −0.59 / +7.0 |
| Minimum / maximum | −300.18 (SEA → EAF, less than 1 t at baseline) / +22.03 (US_W → MX_W) |
| Pairs with at least 1 Mt: number, largest \|t\| | 185; 18.71 (US_G → CARIB) |
| Share of baseline tonnes with \|t\| > 5 | 20.2% |

Baseline tonnes by size of the term: \|t\| = 0 on 1,104.4 Mt (222 pairs); 0–1: 88.4 Mt (29); 1–5: 568.1 Mt (93); 5–10: 334.3 Mt (51); above 10: 112.0 Mt (66).

Largest terms on pairs with at least 1 Mt:

| Exporter → importer | BACI (Mt) | Effective cost C (USD/t) | t (USD/t) |
|---|---|---|---|
| US_G → CARIB | 3.78 | 3.59 | +18.71 |
| KR:RUS → EU_N:ban (banned) | 3.04 | 28.41 | −15.68 |
| US_E → CARIB | 1.10 | 4.72 | +15.29 |
| SA_W → US_W:ban | 2.46 | 9.38 | +14.32 |
| BALTIC:RUS → EU_N:ban (banned) | 8.83 | 2.09 | +13.24 |
| CARIB → US_G:ban | 12.21 | 3.54 | +13.22 |
| CARIB → US_E:ban | 17.11 | 4.65 | +12.31 |
| EU_N → BALTIC:ban | 24.84 | 2.14 | +11.84 |
| US_E → EU_N:ban | 20.41 | 8.04 | +11.77 |
| MED_W → EU_N:ban | 11.43 | 4.41 | +11.39 |

Signs: the 35 terms on new pairs are all positive (they make a new supplier dearer). On baseline pairs, 148 terms are negative (an observed supplier is made cheaper) and 91 positive.

The largest negative terms (−300 to −41 USD/t) are all on baseline pairs with almost no tonnes (less than 100 t each; 102 of the 461 baseline pairs have less than 1,000 t), e.g. SEA → EAF, ZA → OMAN, China → Caribbean. Their cheapest route is expensive (C = 65–316 USD/t): these tiny pairs have unusual values per tonne, which enter the holding cost. So the observed pattern is only optimal with a large negative term. Together they carry less than 0.001 Mt. These terms are kept, as a documented caveat (Checkpoint 5 answers). What matters for the results is the tonne-weighted picture: mean |t| 2.55 USD/t on baseline pairs, 20.2% of baseline tonnes with |t| > 5, and at most 18.71 USD/t on the 185 pairs with at least 1 Mt.

### Validations A and B, Model S vs Model F (relative caps)

Percent change against the model's own baseline; observed against 2019–23 (and Jan–Oct 2023).

| Validation | Passage | Observed | Model F | S0 | **Model S** |
|---|---|---|---|---|---|
| A: Red Sea 2024 | Suez | −51.2% (−60.2%) | −59.8% | −56.9% | −54.7% |
| A: Red Sea 2024 | **Cape of Good Hope** | +82.8% (+73.0%) | +42.5% | +42.9% | +35.7% |
| A: Red Sea 2024 | **Southeast Asian straits** | +21.1% (+4.3%) | +0.5% | +0.2% | −1.8% |
| B: Hormuz 2026 | Suez | −44.8% (−55.0%) | −53.2% | −53.8% | −53.1% |
| B: Hormuz 2026 | **Cape of Good Hope** | +102.4% (+91.5%) | +23.5% | +35.9% | +31.6% |
| B: Hormuz 2026 | **Southeast Asian straits** | +20.4% (+3.8%) | −14.4% | −10.8% | −11.6% |
| B: Hormuz + Bab-el-Mandeb 2026 | Suez | −40.0% (−51.1%) | −62.6% | −61.8% | −62.8% |
| B: Hormuz + Bab-el-Mandeb 2026 | **Cape of Good Hope** | +82.4% (+72.6%) | +30.7% | +42.5% | +37.3% |
| B: Hormuz + Bab-el-Mandeb 2026 | **Southeast Asian straits** | +19.1% (+2.6%) | −16.7% | −13.3% | −14.7% |

| Validation | MAE vs 2019–23, F / S0 / S | MAE vs Jan–Oct 2023, F / S0 / S | Signs right, F / S0 / S | Unserved crude, F / S |
|---|---|---|---|---|
| A: Red Sea 2024 | 23.1 / 22.1 / 24.5 pp | 11.6 / 12.5 / 16.3 pp | 3 / 3 / 2 of 3 | 0 / 0 Mt |
| B: Hormuz 2026 | 40.7 / 35.6 / 37.1 pp | 29.3 / 23.8 / 25.7 pp | 2 / 2 / 2 of 3 | 546.4 / 543.2 Mt |
| B: Hormuz + Bab-el-Mandeb 2026 | 36.7 / 31.3 / 33.9 pp | 24.2 / 18.9 / 21.4 pp | 2 / 2 / 2 of 3 | 546.4 / 543.2 Mt |

- **Cape magnitude:**
  - In validation B, Model S is 7–8 percentage points closer to observed than Model F: +31.6% against +23.5% in stage 1, +37.3% against +30.7% in stage 2. It is still far below the observed +102.4% and +82.4%.
  - In validation A, Model S is further from observed: +35.7% against +42.5%.
- **Southeast Asian straits:**
  - The sign is still wrong in both stages of validation B: −11.6% and −14.7% (observed +20.4% and +19.1%; against Jan–Oct 2023 +3.8% and +2.6%).
  - In validation A, Model S turns the small rise of Model F (+0.5%) into a small fall (−1.8%). So Model S has 2 of 3 signs right in validation A, against 3 of 3 for Model F.
- **Validation A is reported as it is** (Checkpoint 5 answers). Model S targets crude re-sourcing, which mattered in 2026, not in 2024.
- **The calibration costs some of the gain of S0:** without the terms, the Cape in validation B is +35.9% and +42.5%. With the terms, importers stay closer to their 2024 suppliers.
- **Sensitivity** (terms re-fitted in every run; Cape, stage 1 / stage 2):
  - δ × 0: +34.5% / +43.5%;
  - δ × 2: +29.9% / +36.9%;
  - supply +5%: +34.0% / +39.4%.
  - The Southeast Asian straits stay negative in every run of validation B (−9.0% to −14.7%) and of validation A (−0.3% to −1.8%).
  - MAE in validation B, stage 1: 32.6 (δ × 0) to 37.9 pp (δ × 2); stage 2: 30.5 to 33.9 pp.
  - Unserved crude in validation B: 543.2 Mt with no spare supply, 472.4 Mt with supply +5%.
  - δ × 0, reported as it is (Checkpoint 5 answers): with δ = 0 the LP has multiple optimal solutions (degeneracy). The b-copy and the e-copy of a pair then cost the same, so the 2024 pattern is optimal but not unique, and the solver returns another optimum: 1,411.2 Mt (63.9%) changes supplier at baseline. δ × 2 and supply +5% reproduce the BACI pattern exactly.

### Closures, Model S vs Model F

| Closed | Δ social, F | Δ social, S | S − F | Net lost trade, F / S | Lost-trade share, F / S | Class (both) | Unserved crude, F / S (Mt) |
|---|---|---|---|---|---|---|---|
| Hormuz + Bab-el-Mandeb | 613.60 | 604.78 | −8.82 | 578.59 / 565.44 | 94% / 93% | non-substitutable | 546.4 / 543.2 |
| Hormuz | 579.93 | 571.47 | −8.46 | 578.60 / 565.46 | 100% / 99% | non-substitutable | 546.4 / 543.2 |
| Bosporus | 167.78 | 163.34 | −4.44 | 164.22 / 161.12 | 98% / 99% | non-substitutable | 82.5 / 74.2 |
| Gibraltar | 57.07 | 46.64 | −10.43 | 9.94 / −0.01 | 17% / 0% | substitutable | 0 / 0 |
| Suez + Panama | 48.23 | 48.05 | −0.18 | 0 / 0 | 0% / 0% | substitutable | 0 / 0 |
| Bab-el-Mandeb | 37.70 | 36.28 | −1.41 | 0 / 0 | 0% / 0% | substitutable | 0 / 0 |
| Suez | 33.72 | 33.55 | −0.18 | 0 / 0 | 0% / 0% | substitutable | 0 / 0 |
| Panama | 11.54 | 11.54 | −0.00 | 0 / 0 | 0% / 0% | substitutable | 0 / 0 |
| Malacca | 6.95 | 6.95 | −0.00 | 0 / 0 | 0% / 0% | substitutable | 0 / 0 |

(bn USD/yr.)
- No closure changes class, and none is borderline or clipped in either model.
- Gibraltar: Model F leaves 157.2 Mt more unserved than at baseline (169.0 Mt in all); Model S leaves none (11.8 Mt, the baseline level).
- Sensitivity, Δ social of the Hormuz closure: δ × 0 566.27 bn; δ × 2 575.85 bn; supply +5% 550.21 bn. Bosporus: 162.94, 163.65 and 143.64 bn.
- The classes are the same in all four Model S runs; none is borderline or clipped.

## Five findings

1. Closing Hormuz raises total cost by 578.84 bn per year. Its social cost of 579.93 bn is 1.33 bn rerouting and 578.60 bn net lost trade: lost-trade share 100%, non-substitutable. 1,324.4 Mt goes unserved. 240.7 Mt of its 1,467.8 Mt is still served, with East-West + Abu Dhabi (234.0 Mt) and Goreh–Jask (14.9 Mt) full. The Bosporus is the only other non-substitutable chokepoint: 166.73 bn, lost-trade share 98%, 38.2 of its 456.8 Mt still served.
2. Gibraltar, Bab-el-Mandeb, Suez, Panama and Malacca are substitutable, with lost-trade shares of 17%, 0%, 0%, 0% and 0%. Their social costs are 57.07, 37.70, 33.72, 11.54 and 6.95 bn. No main result is borderline. In 33 of 35 sensitivity runs the classes stay the same. Gibraltar becomes non-substitutable with shipping cost ×0.5 (51%, borderline) and at capacity percentile 49.5 (69.6%), and Bab-el-Mandeb at capacity percentile 49.5 (54.0%, borderline).
3. With the penalty floor, no trade outside Central Asia is unserved at baseline (before: 21.27 Mt in all). The 11.83 Mt still unserved is a result: Central Asian dry-bulk exports are gateway-capacity constrained at baseline (Kazakh dry bulk 11.18 of 23.33 Mt), consistent with the 2026 reports of Russian rail bottlenecks. It depends on the headroom assumption: 2.39 Mt with s = 1 for the inland nodes' trade, 0.02 Mt with headroom ×2. Kazakh coal via Russian ports is 7.68 Mt in the model, against 11.7 Mt observed (13.07 Mt with s = 1).
4. Robustness check, supplier switching for crude oil (Model S, with the ban on Russian crude imports and calibrated pair terms, so that the 2024 pattern is reproduced exactly): in the 2026 validation the Cape rises by +31.6% and +37.3% (Model F: +23.5% and +30.7%; observed: +102.4% and +82.4%). The Southeast Asian straits still have the wrong sign: −11.6% and −14.7% (observed: +20.4% and +19.1%; +3.8% and +2.6% against Jan–Oct 2023). Mean absolute error falls from 40.7 to 37.1 pp (stage 1) and from 36.7 to 33.9 pp (stage 2), but rises in validation A (23.1 to 24.5 pp). Closure costs are 0–18% lower (Hormuz 571.47 against 579.93 bn), and no closure changes class.
5. The Hormuz closure costs the United Arab Emirates 18.64% of GDP, Bahrain 18.50%, Iraq 16.73%, Kuwait 16.36% and Qatar 16.26%. A Bosporus closure costs Ukraine 12.56%, Kazakhstan 1.94% and Central Asia 1.17% of GDP (6.33 bn). Kazakhstan's BTC capacity is then worth 320.16 USD per tonne. A Suez closure costs Egypt 2.55% of GDP, mostly toll revenue (8.60 of 9.33 bn). A Panama closure costs Panama 4.25% (toll revenue 3.72 of 3.85 bn).
