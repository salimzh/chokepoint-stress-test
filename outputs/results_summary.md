# Results summary — Phase 4c (2026-12-06): Central Asian gateways, and Phase 4 re-run with them

All money is in USD per year (2024 trade, BACI HS22 V202601). Tonnes are per year. Observed tonnes come from IMF PortWatch (data as of 2026-11-29). "2019–23" means the pre-crisis mean, 2019-01-01 to 2023-10-31; "Jan–Oct 2023" means 2023-01-01 to 2023-10-31. Tables are in `outputs/tables/` (columns: `docs/data_dictionary.md` §5 and §6).

Changes since the previous re-run (2026-12-06, before Phase 4c):
- **Central Asian gateways (Phase 4c).** Kazakhstan, Uzbekistan, Kyrgyzstan, Tajikistan, Turkmenistan and Armenia are inland nodes. They reach the sea through land gateways with their own costs and capacities: Russian rail to the Black Sea and the Baltic, the CPC, Atyrau–Samara and BTC oil pipelines, the Middle Corridor to Poti and Türkiye, China to Lianyungang, Iran to Bandar Abbas, and, for Armenia, Georgia to Poti. Before, they reached the sea only through the Black Sea region. The gateways are part of the main model, so every Phase 3–4 number below changed.
- **Trade of the five Central Asian countries with China or Russia** is land trade (16 country pairs, 0.72% of world tonnes; e.g. Turkmen gas to China, 19.0 Mt).
- **Norway is removed** from the continental-Europe land rule (Norway → Poland is 78% crude oil by tanker).
- The Bosporus fit is also shown against observed 2024 tonnes.
- **Substitutability index:** an index outside [−0.01, 1.01] no longer stops the program. It is clipped to [0, 1] and flagged (`index_clipped`), because a closure can free room on a row that binds at baseline (see `docs/model.md` §1). The index is empty when the social cost does not rise.

Still in force from the Checkpoint 4b follow-ups:
- Only crude oil may use the bypass pipelines.
- Continental Europe (EU, Moldova, Belarus, Western Balkans, Switzerland) is land trade.
- The ±20% cap rule applies in the validations.
- The 50% classification rule with the borderline band 45–55% is used.
- The Drewry composite index is the general-cargo freight rate.
- Central Asia and Armenia keep `provisional` = True in `incidence.csv` until Checkpoint 4c is approved.

## Baseline and calibration (in-sample)

| Quantity | Value |
|---|---|
| Sea demand kept in the model (BACI, before scaling) | 10.15 bn t, 13.98 tn USD |
| of which energy (HS 27 except electricity) | 4.51 bn t (44.4%) |
| of which crude oil (HS 2709) | 1.75 bn t (17.2%) |
| of which Central Asia and Armenia (inland nodes) | 112.1 Mt (Kazakhstan's exports: 69.3 Mt liquid bulk, 18.5 Mt dry bulk, 3.5 Mt general cargo) |
| Trade removed only by the continental Europe rule / only by the Central Asia–China/Russia rule | 0.23% / 0.24% of world tonnes |
| Scale factor s (Malacca + Suez + Panama: observed 3,858 Mt / modeled 3,056 Mt) | 1.2624 |
| Panama friction f (fitted so that baseline Panama flow ≈ observed 321.7 Mt) | 2.88 USD/t (modeled flow 323.2 Mt) |
| Total cost (LP objective) | 319.05 bn |
| Shipper cost (incl. tolls) / real resource cost (excl. tolls) | 318.03 bn / 305.68 bn (friction 0.93 bn, pipeline tariffs 1.08 bn) |
| Toll revenue: Suez (Egypt) / Panama (Panama) | 8.62 bn / 3.73 bn |
| Toll revenue check, modeled / official (sanity check only) | Suez 1.08, Panama 1.11 |
| Canal authority cargo vs PortWatch tonnes | Suez 1,177 vs 1,001 Mt; Panama 290 vs 322 Mt |
| Unserved trade | 21.27 Mt (2.03 bn USD), of which 18.58 Mt Central Asian (17.27 Mt Kazakh dry-bulk exports) |
| Binding constraints | no chokepoint, no bypass pipeline; gateways CPC (4.05 USD/t), Middle Corridor (5.83 USD/t), Iran (23.49 USD/t); 252 of 1,357 Panama ship-size rows |
| Modeled vs observed tonnes, 9 rows (Southeast Asian straits combined) | Pearson r 0.977, Spearman ρ 0.933 |
| Modeled vs observed tonnes, 10 rows (single straits) | Pearson r 0.890, Spearman ρ 0.903 |
| Bosporus, modeled vs observed | 459.2 Mt vs 436.5 Mt (2019–23, ratio 1.05) and 433.4 Mt (2024, ratio 1.06); before Phase 4c 529.7 Mt (1.21) |
| Gibraltar, modeled vs observed baseline tonnes | 1,748.8 vs 1,275.6 Mt (ratio 1.37) |

Most of the baseline unserved trade is Kazakh dry bulk: 17.27 of 23.35 Mt (scaled) of its overseas exports are not shipped. For these goods rail plus sea costs more than the lost-trade penalty, which is half their value. Example: Kazakhstan → western Mediterranean, 88 USD/t, penalty 44 USD/t; rail to the Black Sea alone is 75 USD/t.

Bypass pipelines at baseline (crude oil only; capacity = EIA total):

| Pipelines | Capacity | Used | Spare |
|---|---|---|---|
| Saudi East-West + UAE Abu Dhabi | 234.0 Mt | 96.0 Mt (41%) | 138.0 Mt |
| Goreh–Jask (Iran) | 14.9 Mt | 0 | 14.9 Mt |
| SUMED (Egypt) | 124.5 Mt | 119.7 Mt (96%) | 4.8 Mt |

BACI crude exports from the pipeline exit regions, before scaling: Saudi Arabia from the Red Sea 90.2 Mt, UAE from the Gulf of Oman 32.7 Mt.

## 4.1 Validation A — Red Sea crisis 2024 (out-of-sample)

Bab-el-Mandeb and Panama are capped at their observed 2024 change. The ±20% rule adds no other chokepoint.
- Relative caps (primary): 587.7 Mt and 273.1 Mt.
- Absolute caps (robustness): 424.1 Mt and 271.9 Mt.

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −51.2% | −60.2% | −59.9% | −54.5% |
| Bab-el-Mandeb (capped) | −58.4% | −66.0% | −58.4% | −70.0% |
| Cape of Good Hope | +82.8% | +73.0% | +42.4% | +51.0% |
| Panama (capped) | −15.5% | −14.2% | −15.5% | −15.9% |
| **Southeast Asian straits** | +21.1% | +4.3% | +0.5% | +0.5% |
| of which Malacca | +22.4% | +3.5% | −15.2% | −20.3% |
| of which Sunda + Lombok | +18.1% | +6.2% | +19.9% | +26.2% |

Fit on the three compared, uncapped rows (Suez, Cape, Southeast Asian straits), as mean absolute error and signs right:

| Caps | vs 2019–23 | vs Jan–Oct 2023 |
|---|---|---|
| Relative | 23.2 pp, signs 3 of 3 | 11.6 pp, 3 of 3 |
| Absolute | 18.6 pp, 3 of 3 | 10.5 pp, 3 of 3 |

| Caps | Δ total cost | Δ real resource cost | Suez tolls | Panama tolls | Lost-trade share |
|---|---|---|---|---|---|
| Relative | +6.60 bn | +12.35 bn | −5.17 bn | −0.58 bn | 0% |
| Absolute | +11.44 bn | +16.74 bn | −4.70 bn | −0.59 bn | 0% |

## 4.2 Validation B — 2026 (out-of-sample)

Both stages cap Hormuz and Bab-el-Mandeb at their observed change in the window. The ±20% rule adds nothing in stage 1 and adds the Bosporus in stage 2.

**Stage 1** (2026-03-02 to 07-19): Hormuz −92.6%, Bab-el-Mandeb −50.5%.

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −44.8% | −55.0% | −53.2% | −61.0% |
| Cape of Good Hope | +102.4% | +91.5% | +23.5% | +32.9% |
| Southeast Asian straits | +20.4% | +3.8% | −15.4% | −15.6% |

**Stage 2** (2026-07-20 to 11-29): Hormuz −97.6%, Bab-el-Mandeb −66.5%, Bosporus −48.4% (all capped).

| Chokepoint | Observed vs 2019–23 | Observed vs Jan–Oct 2023 | Model, relative caps | Model, absolute caps |
|---|---|---|---|---|
| Suez | −40.0% | −51.1% | −62.9% | −68.0% |
| Cape of Good Hope | +82.4% | +72.6% | +30.2% | +36.6% |
| Southeast Asian straits | +19.1% | +2.6% | −17.7% | −18.1% |

Mean absolute error on the three compared rows:

| Stage | Relative caps, vs 2019–23 | Relative caps, vs Jan–Oct 2023 | Absolute caps, vs 2019–23 | Absolute caps, vs Jan–Oct 2023 |
|---|---|---|---|---|
| Stage 1 | 41.0 pp | 29.7 pp | 40.6 pp | 28.0 pp |
| Stage 2 | 37.3 pp | 24.8 pp | 37.0 pp | 24.5 pp |

Signs are right on 2 of 3 rows in every case; the Southeast Asian straits row has the wrong sign.

| Stage, relative caps | Δ total cost | Lost trade | Unserved | of which energy | Lost-trade share |
|---|---|---|---|---|---|
| Stage 1 | +334.40 bn (absolute caps: +357.98 bn) | 347.28 bn | 1,221.3 Mt (696.60 bn USD) | 924.8 Mt (561.48 bn USD) | 97.7% (absolute: 96.6%) |
| Stage 2 | +459.72 bn (absolute caps: +475.79 bn) | 473.87 bn | 1,478.0 Mt (949.76 bn USD) | 961.6 Mt (568.38 bn USD) | 97.3% (absolute: 96.4%) |

## 4.3 Closure value and 4.5 combined scenarios

Δ social cost = real resource cost + lost trade (tolls excluded) = rerouting + net lost trade, where net lost trade = lost trade + saved shipping. The substitutability index is the lost-trade share: net lost trade / Δ social cost. Non-substitutable when it is above 50%. Borderline when it is between 45% and 55%: no closure or combined scenario is borderline, and no index had to be clipped.

| Rank | Closed | Δ total | Δ social | Rerouting | Lost trade | Saved shipping | Net lost trade | Lost-trade share | Class | Unserved (Mt) | Still served (Mt of its trade) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Hormuz | 556.98 bn | 558.07 bn | 1.44 bn | 578.73 bn | −22.10 bn | 556.63 bn | 100% | non-substitutable | 1,331.8 | 254.8 of 1,466.4 |
| 2 | Bosporus | 158.49 bn | 159.54 bn | 4.28 bn | 162.40 bn | −7.14 bn | 155.26 bn | 97% | non-substitutable | 441.4 | 41.7 of 459.2 |
| 3 | Gibraltar | 55.24 bn | 54.89 bn | 47.31 bn | 10.07 bn | −2.48 bn | 7.59 bn | 14% | substitutable | 180.5 | 1,614.2 of 1,748.8 |
| 4 | Bab-el-Mandeb | 31.38 bn | 37.72 bn | 37.72 bn | 0 | 0 | 0 | 0% | substitutable | 21.3 | all |
| 5 | Suez | 25.69 bn | 33.75 bn | 33.75 bn | 0 | 0 | 0 | 0% | substitutable | 21.3 | all |
| 6 | Panama | 8.48 bn | 11.55 bn | 11.55 bn | 0 | 0 | 0 | 0% | substitutable | 21.3 | all |
| 7 | Malacca | 6.69 bn | 6.95 bn | 6.95 bn | 0 | 0 | 0 | 0% | substitutable | 21.3 | all |
| — | Hormuz + Bab-el-Mandeb | 584.82 bn | 591.81 bn | 35.21 bn | 578.58 bn | −21.99 bn | 556.60 bn | 94% | non-substitutable | 1,330.5 | 1,499.2 of 2,710.7 |
| — | Suez + Panama | 35.92 bn | 48.27 bn | 48.27 bn | 0 | 0 | 0 | 0% | substitutable | 21.3 | all |

(21.3 Mt is unserved already at baseline.)

Before Phase 4c, the Bosporus closure cost 226.94 bn, its baseline flow was 529.7 Mt, and none of it was still served. Two changes in Phase 4c affect these numbers (their separate effects were not computed):
- Central Asia's trade with China and Russia is land trade now; before, it crossed the Bosporus in the model.
- Central Asian trade can leave through other gateways: 41.7 Mt of the Bosporus's baseline trade is still served.

Robustness note, the earlier log rule (USD per tonne). It gives the same class in all nine scenarios:

| Closed | Average shadow price (Δ total / baseline tonnes) | Rerouting premium | Lost-trade penalty | Class (log rule) |
|---|---|---|---|---|
| Hormuz | 379.83 | 5.62 | 430.45 | non-substitutable |
| Bosporus | 345.13 | 102.65 | 415.78 | non-substitutable |
| Gibraltar | 31.59 | 29.62 | 1,384.45 | substitutable |
| Bab-el-Mandeb | 22.21 | 22.21 | 1,625.08 | substitutable |
| Suez | 20.23 | 20.23 | 1,770.90 | substitutable |
| Panama | 26.25 | 26.25 | 2,372.38 | substitutable |
| Malacca | 2.95 | 2.95 | 1,088.50 | substitutable |
| Hormuz + Bab-el-Mandeb | 215.74 | 19.55 | 1,028.06 | non-substitutable |
| Suez + Panama | 22.55 | 22.55 | 1,891.94 | substitutable |

Bypass pipeline use when a chokepoint is closed (Mt/yr; capacity 234.0 / 14.9 / 124.5):

| Closed | East-West + Abu Dhabi | Goreh–Jask | SUMED |
|---|---|---|---|
| none (baseline) | 96.0 | 0 | 119.7 |
| Hormuz | 234.0 (full) | 14.9 (full) | 23.7 |
| Bab-el-Mandeb | 96.0 | 0 | 124.5 (full) |
| Gibraltar | 33.3 | 0 | 124.5 (full) |
| Bosporus | 93.7 | 0 | 117.0 |
| Hormuz + Bab-el-Mandeb | 234.0 (full) | 14.9 (full) | 116.1 |

The Suez closure lowers Egypt's toll revenue by 8.62 bn. The Panama closure lowers Panama's by 3.73 bn.

## 4.4 Value curves (shadow price, USD per tonne of capacity)

No step of any value curve is borderline or clipped.

| Chokepoint | Binds from (share of capacity) | at 80% | at 50% | at 20% | Lost-trade share at 50% |
|---|---|---|---|---|---|
| Hormuz | 70% | 0 | 270.59 | 291.52 | 98% |
| Bosporus | 60% | 0 | 57.60 | 267.29 | 90% |
| Gibraltar | 90% | 3.85 | 20.97 | 35.68 | 0% |
| Bab-el-Mandeb | 90% | 2.30 | 10.06 | 36.21 | 0% |
| Suez | 80% | 1.34 | 8.36 | 36.01 | 0% |
| Panama | 70% | 0 | 7.54 | 41.06 | 0% |
| Malacca | 60% | 0 | 1.43 | 2.14 | 0% |

## 4.6 Country incidence (cost / GDP)

Kazakhstan, Kyrgyzstan, Tajikistan, Turkmenistan, Uzbekistan and Armenia are still marked `provisional` until Checkpoint 4c is approved. Their numbers now come from the gateway model: Phase 4c below, same numbers as in `incidence.csv`. They are left out of the "top 3" column.

| Scenario | Top 3 countries | Top Central Asian / Armenian country |
|---|---|---|
| Hormuz | BHR 17.63%, ARE 17.29%, KWT 16.73% | TKM 0.09% |
| Bosporus | UKR 12.08%, GEO 7.38%, BGR 6.88% | KAZ 1.60% (TKM 0.23%, ARM 0.16%) |
| Gibraltar | MAR 1.09%, LBY 0.94%, TUN 0.69% | ARM 0.11% |
| Bab-el-Mandeb | MHL 2.07%, EGY 2.05%, ERI 1.07% | TKM 0.05% |
| Suez | EGY 2.56%, MHL 1.66%, MLT 0.29% | TKM 0.05% |
| Panama | PAN 4.25%, NIC 0.25%, SLV 0.17% | 0.00% |
| Malacca | EGY 0.17%, OMN 0.09%, DJI 0.06% | ARM 0.01% |
| Hormuz + Bab-el-Mandeb | BHR 17.63%, ARE 17.32%, KWT 16.73% | TKM 0.11% |
| Suez + Panama | PAN 4.25%, EGY 2.56%, MHL 1.70% | TKM 0.05% |

Bosporus: Moldova is fourth (6.16%). Kazakhstan is sixth of all countries (1.60%). Before Phase 4c, Kyrgyzstan was the most exposed Central Asian country (9.17%), followed by Turkmenistan (8.56%) and Armenia (8.31%).

## 4.8 Sensitivity

35 runs besides the base run. Each run re-fits s and f and redoes the 7 closures (1,668 s in all).

- Spearman ρ of the closure values against the base run is ≥ 0.964 in all 35 runs.
- The ranking is unchanged in 33 runs. In the other 2, Panama and Malacca (ranks 6 and 7) swap: liquid-bulk shipping cost high, and general-cargo Panama share ×0.5.
- The order of ranks 1–5 is the same in all 35 runs.
- The class is the same as in the base run in 34 of 35 runs. The exception is capacity percentile 49.5: Gibraltar becomes non-substitutable (lost-trade share 66.0%).
- Borderline closures (share 45–55%): 2 of 252.
  - Shipping cost ×0.5 (all classes): Gibraltar, 49%, still substitutable.
  - Capacity percentile 49.5: Bab-el-Mandeb, 49.9%, still substitutable.
- Index clipped to [0, 1]: 1 of 252, capacity percentile 49.5 / Malacca. Rerouting 6.22 bn, net lost trade −0.21 bn: closing Malacca frees room at Bab-el-Mandeb and Suez for Gulf dry bulk that was unserved at baseline in that run.
- Lost-trade share:
  - Hormuz 100% and Bosporus 97–100% in every run.
  - Gibraltar 0–66.0%.
  - Bab-el-Mandeb 0–7% except 49.9% at capacity percentile 49.5.
  - Suez 0% (at most 0.4%) except 13.8% at capacity percentile 49.5.
  - Panama and Malacca 0% (at most 0.7%).
- Robustness note: the old log rule gives a different class in 1 of 252 closures (capacity percentile 49.5 / Gibraltar).
- The Bosporus closure value ranges from 77.22 bn (lost-trade factor 0.25) to 320.79 bn (lost-trade factor 1.0).

| Hormuz closure value | |
|---|---|
| Lost-trade factor 0.25 / 0.5 (base) / 0.75 / 1.0 | 270.33 / 556.98 / 846.02 / 1,134.32 bn |
| Pipeline capacity ×0.5 / no pipelines | 583.29 / 609.94 bn |
| Pipeline tariff ×0.5 / ×1.5 | 556.82 / 557.31 bn |

Freight rate of one class at ×0.5 / ×1.5 of its central value (closure values, bn USD/yr; base Hormuz 556.98, Suez 25.69, Panama 8.48):

| Class | Hormuz | Suez | Panama |
|---|---|---|---|
| Liquid bulk ×0.5 / ×1.5 | 602.50 / 535.83 | 25.58 / 26.93 | 9.16 / 7.69 |
| Dry bulk ×0.5 / ×1.5 | 594.49 / 520.35 | 25.41 / 26.25 | 9.12 / 7.36 |
| General cargo ×0.5 / ×1.5 | 560.84 / 553.06 | 18.37 / 32.93 | 5.66 / 11.31 |

- Pipelines at baseline change with the parameters.
  - East-West + Abu Dhabi carries 96.0 Mt at base. It carries 0 Mt with the pipeline tariff ×1.5, the shipping cost ×0.5 or the liquid-bulk shipping cost ×0.5, and 234.0 Mt (full) at capacity percentile 49.5.
  - SUMED carries 119.7 Mt at base. It is full with shipping cost ×0.5 (all classes, liquid bulk or dry bulk) and with pipeline capacity ×0.5 (62.2 Mt).
- Panama closure value ranges from 4.89 bn (general-cargo Panama share ×0.5) to 11.31 bn (general-cargo shipping cost ×1.5).
- Re-fitted Panama friction ranges from 0 USD/t (shipping cost ×0.5, capacity percentile 49.5) to 8.91 USD/t (liquid-bulk shipping cost high).
- Europe–US run: 89.6 Mt (before scaling) moved off US_W.
  - With f re-fitted: f = 1.95 USD/t, Panama flow 322.0 Mt, Panama closure 7.15 bn (base 8.48 bn).
  - With f fixed at 2.88: Panama flow 300.7 Mt, Panama closure 6.90 bn.

## Phase 4c — Central Asian gateways (docs/central_asia_gateways.md)

All changes are against S1 (current capacities). S6.x = scenario x with the policy capacities: Middle Corridor 10 Mt, Kazakh BTC 7 Mt.

### Validation: baseline gateway flows vs observed 2025 (gateways doc §2.6)

Modeled flows are scaled by s = 1.2624; "unscaled" = modeled / s (BACI tonnes).

| Gateway | Observed 2025 (Mt) | Modeled (Mt) | Unscaled (Mt) | Modeled / observed | Capacity (Mt) | Shadow price (USD/t) | Rank observed / modeled |
|---|---|---|---|---|---|---|---|
| CPC, Kazakh oil | 64.80 | 72.50 | 57.43 | 1.12 | 72.50 | 4.05 | 1 / 1 |
| Russian rail, Kazakh exports | 21.50 | 14.92 | 11.82 | 0.69 | 25.80 (all countries) | 0 | 2 / 2 |
| Atyrau–Samara, Kazakh oil | 9.20 | 9.62 | 7.62 | 1.05 | 17.43 | 0 | 3 / 3 |
| Lianyungang | 5.16 | 1.74 | 1.38 | 0.34 | 7.74 | 0 | 4 / 6 |
| Iran (Kazakhstan 3.5 + Uzbekistan 1.5) | 5.00 | 7.50 | 5.94 | 1.50 | 7.50 | 23.49 | 5 / 4 |
| Middle Corridor (TITR), total | 4.12 | 4.50 | 3.56 | 1.09 | 4.50 | 5.83 | 6 / 5 |
| BTC, Kazakh oil | 1.26 | 0 | 0 | 0 | 2.20 | 0 | 7 / 7 |
| Kazakh oil, three pipelines | 75.26 | 82.12 | 65.05 | 1.09 | — | — | — |
| Russian ports, Kazakh coal (model: all dry bulk) | 11.70 | 6.08 | 4.82 | 0.52 | — | — | — |
| Iran, Kazakhstan / Uzbekistan | 3.50 / 1.50 | 0.61 / 2.67 | — | 0.17 / 1.78 | — | — | — |

The three largest gateways have the same order in the model as observed: CPC, Russian rail, Atyrau–Samara. CPC, the Middle Corridor and Iran are full at baseline. The model sends no Kazakh oil through BTC, which costs more than CPC and Atyrau–Samara. The observed Middle Corridor and Lianyungang volumes include transit cargo of other countries.

### Scenarios — world and Central Asia (5 countries)

| Scenario | Δ total (world) | Δ social (world) | Lost-trade share (world) | Central Asia cost | % of GDP |
|---|---|---|---|---|---|
| S2 Bosporus closed | 158.49 bn | 159.54 bn | 97% | 5.17 bn | 0.95% |
| S3 Russian rail restricted (dry bulk −97%) | 0.16 bn | 0.17 bn | 23% | 0.08 bn | 0.015% |
| S4 Hormuz closed | 556.98 bn | 558.07 bn | 100% | 0.12 bn | 0.023% |
| S5 Hormuz + Bab-el-Mandeb + Russian rail restricted | 585.07 bn | 592.05 bn | 94% | 0.31 bn | 0.058% |
| S6.1 policy, no shock | −0.02 bn | −0.02 bn | — | −0.01 bn | −0.002% |
| S6.2 policy + Bosporus closed | 156.89 bn | 157.93 bn | 97% | 4.37 bn | 0.80% |
| S6.3 policy + Russian rail restricted | 0.04 bn | 0.03 bn | 27% | 0.02 bn | 0.003% |
| S6.4 policy + Hormuz closed | 556.88 bn | 557.97 bn | 100% | 0.08 bn | 0.014% |
| S6.5 policy + S5 | 584.87 bn | 591.86 bn | 94% | 0.22 bn | 0.040% |

**Check (gateways doc §2.5, item 4):** with Hormuz closed (S4, S5), the Iranian gateway carries 0 Mt to or from regions outside the Gulf, against 5.94 Mt at baseline. All 2,023 such routes cross Hormuz. Only trade with the Gulf region itself (2.47 Mt) still uses Bandar Abbas.

### Flows by gateway (Mt/yr, both directions)

| Gateway | S1 | S2 | S3 | S4 | S5 | S6.1 | S6.2 | S6.3 | S6.4 | S6.5 |
|---|---|---|---|---|---|---|---|---|---|---|
| G_CPC | 72.50 | 8.16 | 72.50 | 72.50 | 72.50 | 72.50 | 8.16 | 72.50 | 72.50 | 72.50 |
| G_RU_BALTIC (rail + Atyrau–Samara) | 14.47 | 41.78 | 14.07 | 14.47 | 14.05 | 14.26 | 41.64 | 14.07 | 14.46 | 14.05 |
| G_RU_BLACK | 20.26 | 1.45 | 14.09 | 20.94 | 16.30 | 14.97 | 1.59 | 12.72 | 20.53 | 13.13 |
| G_MC_POTI | 4.50 | 0 | 4.50 | 4.50 | 4.50 | 10.00 | 0.36 | 10.00 | 10.00 | 10.00 |
| G_MC_TURKEY | 0 | 4.50 | 0 | 0 | 0 | 0 | 9.64 | 0 | 0 | 0 |
| G_BTC | 0 | 2.20 | 0 | 0 | 0 | 0 | 7.00 | 0 | 0 | 0 |
| G_CN_LYG | 1.74 | 7.74 | 4.54 | 3.03 | 7.74 | 1.74 | 7.74 | 1.78 | 1.88 | 5.83 |
| G_IR_BND | 7.50 | 7.50 | 7.50 | 2.47 | 2.47 | 7.50 | 7.50 | 7.50 | 2.47 | 2.47 |
| G_GE_POTI (Armenia) | 1.96 | 0.18 | 1.96 | 1.91 | 1.91 | 1.96 | 0.18 | 1.96 | 1.91 | 1.91 |

### Gateway shadow prices (USD per tonne of yearly capacity)

| Row | S1 | S2 | S3 | S4 | S5 | S6.1 | S6.2 | S6.3 | S6.4 | S6.5 |
|---|---|---|---|---|---|---|---|---|---|---|
| gw_cpc | 4.05 | 0 | 4.05 | 4.05 | 4.05 | 4.05 | 0 | 4.05 | 4.05 | 4.05 |
| gw_btc | 0 | 278.87 | 0 | 0 | 0 | 0 | 217.08 | 0 | 0 | 0 |
| gw_titr (Middle Corridor) | 5.83 | 115.91 | 38.00 | 33.93 | 55.39 | 4.04 | 54.12 | 9.90 | 5.83 | 24.40 |
| gw_atyrau_samara | 0 | 266.83 | 0 | 0 | 0 | 0 | 205.39 | 0 | 0 | 0 |
| gw_ru_rail | 0 | 93.01 | 0 | 24.03 | 0 | 0 | 31.57 | 0 | 0 | 0 |
| gw_ru_rail_dry (restriction) | — | — | 46.79 | — | 60.82 | — | — | 18.70 | — | 33.19 |
| gw_cn_lyg | 0 | 24.43 | 0 | 0 | 1.87 | 0 | 0 | 0 | 0 | 0 |
| gw_ir | 23.49 | 119.11 | 41.88 | 0 | 0 | 21.70 | 86.50 | 26.96 | 0 | 0 |

The Middle Corridor binds in every scenario. Its shadow price is highest when the Bosporus is closed: 115.91 USD/t, and 54.12 USD/t with the policy capacity of 10 Mt. BTC binds only when the Bosporus is closed: 278.87 USD/t, and 217.08 USD/t at 7 Mt.

### Central Asia's cost by country (% of GDP)

| Country | S2 | S3 | S4 | S5 | S6.2 | S6.3 | S6.4 | S6.5 |
|---|---|---|---|---|---|---|---|---|
| Kazakhstan | 1.600 | 0.020 | 0.007 | 0.035 | 1.387 | 0.006 | 0.000 | 0.029 |
| Uzbekistan | 0.091 | 0.007 | 0.031 | 0.066 | 0.056 | 0.001 | 0.020 | 0.042 |
| Kyrgyzstan | 0.074 | 0.010 | 0.024 | 0.042 | 0.058 | −0.004 | 0.019 | 0.040 |
| Tajikistan | 0.036 | 0.011 | 0.032 | 0.040 | 0.040 | 0.006 | 0.021 | 0.036 |
| Turkmenistan | 0.235 | 0.009 | 0.094 | 0.183 | 0.047 | −0.003 | 0.077 | 0.106 |
| Armenia | 0.156 | 0.000 | 0.007 | 0.082 | 0.156 | 0.000 | 0.007 | 0.082 |
| Central Asia (5) | 0.952 | 0.015 | 0.023 | 0.058 | 0.805 | 0.003 | 0.014 | 0.040 |

Split into rerouting and net lost trade (% of GDP), Bosporus closed (S2) and combined 2026 stress (S5):

| Country | S2 rerouting | S2 net lost trade | S2 unserved (Mt) | S5 rerouting | S5 net lost trade |
|---|---|---|---|---|---|
| Kazakhstan | 0.651 | 0.949 | 43.4 | 0.040 | −0.004 |
| Uzbekistan | 0.043 | 0.049 | 3.6 | 0.062 | 0.005 |
| Kyrgyzstan | 0.037 | 0.037 | 0.4 | 0.037 | 0.005 |
| Tajikistan | 0.032 | 0.004 | 0.1 | 0.037 | 0.004 |
| Turkmenistan | 0.055 | 0.180 | 1.9 | 0.183 | 0.000 |
| Armenia | 0.151 | 0.005 | 0.0 | 0.082 | 0.000 |
| Central Asia (5) | 0.386 | 0.566 | 49.4 | 0.059 | −0.001 |

In USD: the Bosporus closure costs Central Asia 5.17 bn, of which Kazakhstan 4.90 bn. With the policy capacities it costs 4.37 bn, so the policy saves 0.80 bn. In S5 the cost falls from 0.31 bn to 0.22 bn.

A negative net lost trade means that more of the country's trade is shipped than at baseline. Example: with Hormuz closed, room frees up on the Iranian gateway.

### Binding gateway per country

The gateway row with the largest tonnes × shadow price on the country's cheapest routes ("none" = no gateway row binds):

| Country | S1 | S2 | S3 | S4 | S5 | S6.1 | S6.2 | S6.3 | S6.4 | S6.5 |
|---|---|---|---|---|---|---|---|---|---|---|
| Kazakhstan | CPC | Russian rail | Middle Corridor | Russian rail | CPC | CPC | Atyrau–Samara | CPC | CPC | Middle Corridor |
| Uzbekistan | Iran | Iran | Middle Corridor | Russian rail | Middle Corridor | Iran | Russian rail | Iran | Middle Corridor | Middle Corridor |
| Kyrgyzstan | Iran | Russian rail | Middle Corridor | Russian rail | Middle Corridor | Iran | Iran | Iran | Middle Corridor | Middle Corridor |
| Tajikistan | Iran | Iran | Middle Corridor | Russian rail | Middle Corridor | Iran | Middle Corridor | Iran | Middle Corridor | Middle Corridor |
| Turkmenistan | Iran | Iran | Iran | Middle Corridor | Middle Corridor | Iran | Iran | Iran | Middle Corridor | Middle Corridor |
| Armenia | Iran | Iran | Iran | none | none | Iran | Iran | Iran | none | none |

No maritime chokepoint or bypass pipeline is binding on the cheapest routes of any Central Asian country in any scenario.

### Sensitivity (12 runs; Panama friction kept, s re-fitted)

Runs: headroom ×1.0 / 1.5 / 2.0; circuity 1.1 / 1.4; Atyrau–Samara ×0.7 / 1.3; pipeline tariff 11,300 KZT; general-cargo rail rate from container prices (0.0524 and 0.0443 USD/t-km); port handling at Ust-Luga only.

| Result | Central | Range |
|---|---|---|
| Central Asia cost, Bosporus closed (S2) | 0.95% of GDP | 0.83% (Atyrau–Samara ×1.3) to 1.08% (×0.7) |
| Kazakhstan, S2 | 1.60% | 1.42% to 1.80% (same runs) |
| Central Asia, S5 | 0.058% | 0.048% (headroom ×1.0) to 0.068% (container rate June 2026) |
| Middle Corridor shadow price, S1 | 5.83 USD/t | 4.04 (headroom ×1.5) to 32.17 (headroom ×1.0) |
| Middle Corridor shadow price, S2 | 115.91 USD/t | 22.90 (headroom ×2.0) to 141.43 (headroom ×1.0) |
| BTC shadow price, S2 | 278.87 USD/t | 185.86 (headroom ×2.0) to 304.39 (headroom ×1.0) |
| Central Asia, S6.2 (policy + Bosporus) | 0.80% | 0.71% to 0.91% (Atyrau–Samara ×1.3 / ×0.7) |

## Five findings

1. Closing Hormuz raises total cost by 556.98 bn per year. Its social cost of 558.07 bn is 1.44 bn rerouting and 556.63 bn net lost trade (578.73 bn lost trade, −22.10 bn saved shipping): lost-trade share 100%, non-substitutable. 1,331.8 Mt goes unserved. 254.8 Mt of its 1,466.4 Mt is still served, with East-West + Abu Dhabi (234.0 Mt) and Goreh–Jask (14.9 Mt) full. The Bosporus is the only other non-substitutable chokepoint: 158.49 bn, lost-trade share 97%, 41.7 of its 459.2 Mt still served.
2. Gibraltar, Bab-el-Mandeb, Suez, Panama and Malacca are substitutable, with lost-trade shares of 14%, 0%, 0%, 0% and 0%. Their social costs are 54.89, 37.72, 33.75, 11.55 and 6.95 bn. No main result is borderline. In 34 of 35 sensitivity runs the classes stay the same. Gibraltar becomes non-substitutable at capacity percentile 49.5 (66.0%). Two closures are borderline: Gibraltar with shipping cost ×0.5 (49%) and Bab-el-Mandeb at capacity percentile 49.5 (49.9%), both still substitutable.
3. In the 2024 Red Sea validation with relative caps, the model predicts −59.9% at Suez and +42.4% at the Cape of Good Hope. Observed: −51.2% and +82.8% against 2019–23; −60.2% and +73.0% against Jan–Oct 2023. For the Southeast Asian straits it predicts +0.5%; observed +21.1% and +4.3%. Mean absolute error: 23.2 pp against 2019–23, 11.6 pp against Jan–Oct 2023.
4. In both 2026 stages the model underpredicts the Cape: +23.5% and +30.2%, against observed +102.4% and +82.4% (2019–23). It gets the sign of the Southeast Asian straits wrong: −15.4% and −17.7%, against observed +20.4% and +19.1% (+3.8% and +2.6% against Jan–Oct 2023). Mean absolute error: 41.0 pp and 37.3 pp (stage 2 with the Bosporus capped at −48.4%). Lost trade is 97.7% and 97.3% of the social cost.
5. The Hormuz closure costs Bahrain 17.63% of GDP, the United Arab Emirates 17.29%, Kuwait 16.73%, Qatar 15.70% and Iraq 15.44%. A Bosporus closure costs Ukraine 12.08%. With the land gateways, it costs Kazakhstan 1.60% and Central Asia 0.95% of GDP. Before Phase 4c it cost Kyrgyzstan 9.17%. A Suez closure costs Egypt 2.56% of GDP, mostly toll revenue (8.62 of 9.35 bn). A Panama closure costs Panama 4.25% (toll revenue 3.73 of 3.85 bn).
