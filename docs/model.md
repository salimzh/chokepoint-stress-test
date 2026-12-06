# Model notes

This file explains formulas that are not obvious from the code. The model itself is described in [SPEC.md](../SPEC.md) §3 and §4; the parameters are in [config.yaml](../config.yaml) and [parameters.md](parameters.md).

## 1. Splitting the cost of a scenario (SPEC §4.3)

Code: `parts()` in [src/scenarios.py](../src/scenarios.py). Approved by the human after the Checkpoint 4b follow-ups (2026-12-06).

### What is split

A scenario (a closure, a validation, a step of a value curve) changes the **social cost**:

    Δ social cost = Δ real resource cost + Δ lost trade

- **Real resource cost** = what shipping really costs the world: sailing, holding the cargo, Panama friction and pipeline tariffs. Canal **tolls are left out**, because they are a payment from shippers to Egypt or Panama, not a cost to the world.
- **Lost trade** = penalty × tonnes that are no longer shipped. Since the Checkpoint 4c review the penalty is a **revealed-preference floor** (SPEC §3.2):

      P_k = c_min,k + lost_trade_factor × value per tonne_k

  where c_min,k is the cost of pair k's cheapest route at baseline (the route cost the LP minimises, so tolls are included). A trade seen at baseline must be worth at least what it costs to deliver; losing it costs that much plus a share of its value.

### The three parts

For each trade pair k (origin region, destination region, class, energy flag, crude flag):

| Symbol | Meaning |
|---|---|
| x_k(base), x_k(scen) | tonnes of pair k that are shipped, at baseline and in the scenario |
| u_k(base), u_k(scen) | tonnes of pair k that are not shipped (unserved) |
| R_k(base), R_k(scen) | real resource cost of the tonnes of pair k that are shipped |
| c_k = R_k(base) / x_k(base) | baseline real cost per tonne of pair k |
| p_k | lost-trade penalty per tonne of pair k |

Demand is fixed, so x_k + u_k is the same in both solutions: every tonne that stops being shipped becomes unserved, x_k(base) − x_k(scen) = u_k(scen) − u_k(base).

    (a) rerouting cost  = Σ_k [ R_k(scen) − c_k × x_k(scen) ]
                          the extra real cost of the tonnes that are still shipped
    (b) lost trade      = Σ_k p_k × [ u_k(scen) − u_k(base) ]
                          the penalty for the tonnes that are no longer shipped
    (c) saved shipping  = − Σ_k c_k × [ x_k(base) − x_k(scen) ]
                          the baseline real cost of those tonnes, no longer paid (a negative number)

The three parts add up exactly to the change in social cost:

    (a) + (b) + (c) = Σ R(scen) − Σ R(base) + Σ p × Δu = Δ real resource cost + Δ lost trade = Δ social cost

### Netting: net lost trade

    net lost trade = (b) + (c) = lost trade − |saved shipping|

When a tonne is lost, the world loses its value (the penalty) but also stops paying for shipping it. Net lost trade counts only the difference. With the penalty floor, for a pair that was shipped on its cheapest route at baseline, net lost trade per tonne = c_min − (real cost per tonne) + lost_trade_factor × value = **toll of the cheapest route + lost_trade_factor × value** (the toll stays in because c_min includes it and the real cost does not). Then

    Δ social cost = rerouting cost + net lost trade

and both parts are normally ≥ 0.

### Substitutability index

    index = net lost trade / Δ social cost        (shown as 0–100%)

- 0% means the whole cost is rerouting: the trade finds another route (substitutable).
- 100% means the whole cost is lost trade: there is no other route (non-substitutable).
- **Class:** non-substitutable when the index is above 0.5 (`classification.threshold`), substitutable otherwise.
- **Borderline:** the index is within 5 percentage points of the threshold, i.e. between 0.45 and 0.55 (`classification.borderline_band`). These results are flagged in every table (column `borderline`) because a small change in the inputs could flip the class.
- **Empty (NaN):** when Δ social cost is below 1 million USD, the index is not defined: the scenario changes almost nothing, or it makes the world better off (for example a Phase 4c policy run that adds capacity). The index is the share of a *cost*, so it needs a cost.
- **Clipping:** the index is clipped to [0, 1]. The LP solver works with a small tolerance, so the index can come out a little below 0 or above 1 (between −0.01 and 1.01). Until Phase 4c anything further out stopped the program, as a sign of a mistake in the split. Since Phase 4c such values are **real** whenever capacity rows already bind at baseline:
  - the Central Asian gateways bind at baseline (CPC, Middle Corridor, Iran);
  - so does the 49.5-percentile sensitivity run, where Hormuz, Bab-el-Mandeb and Gibraltar bind.

  A closure can then free room on such a row:
  - Trade that was not shipped at baseline is now shipped, so **net lost trade < 0**. Example: in the 49.5-percentile run, closing Malacca sends other trade round the Cape. That frees Bab-el-Mandeb and Suez for 9 Mt of Gulf → western-Mediterranean dry bulk that was unserved at baseline. Result: rerouting 6.22 bn, net lost trade −0.21 bn, raw index −0.035.
  - Or trade is shipped more cheaply, so **rerouting < 0**.

  These results are clipped and flagged in a column `index_clipped` (sensitivity: `clipped_<chokepoint>`) instead of stopping the program. Approved by the human at the Checkpoint 4c review (2026-12-06).

### Example: Hormuz closed (results of the Checkpoint 4b follow-ups, before the penalty floor)

| Part | bn USD/yr |
|---|---|
| (a) rerouting cost | 1.16 |
| (b) lost trade | 565.90 |
| (c) saved shipping | −21.35 |
| net lost trade = (b) + (c) | 544.56 |
| Δ social cost = (a) + net lost trade | 545.72 |
| index = 544.56 / 545.72 | 0.998 → 100%, non-substitutable |

Without netting, lost trade alone (565.90) would be larger than the whole social cost (545.72), and the share would be above 100%.

## 2. Holding cost on land legs (Phase 4c, changed at the Checkpoint 4c review)

Code: `route_costs()` in [src/model.py](../src/model.py), `land_days()` in [src/gateways.py](../src/gateways.py).

    holding = value per tonne × holding_rate_per_day × (sailing days + land days)

| Land leg | Land days |
|---|---|
| Rail with a TITR transit time (Zhana-Karagandy → Poti 17, Kulsary → Poti 9, Zhana-Karagandy → Erzurum 9) | the TITR days (+ km / 261.2 for the Erzurum → Mersin extension) |
| Other rail legs | km / 261.2 km per day (TITR table: 21,937 km in 84 days; `ASSUMPTION`) |
| Pipelines (CPC, Atyrau–Samara, BTC) | 0 (`ASSUMPTION`, as for the bypass pipelines) |

## 3. Supplier switching for crude oil: Model S (Phase 4d, Checkpoint 4d review)

Code: [src/switching.py](../src/switching.py). Model F = the model of Phases 3–4c (fixed bilateral demand) and is the **main model**. Model S is a **robustness check** (human decision at the Checkpoint 4d review).

### 3.1 Units

Crude oil (HS 2709), scaled by $s$. Russia's crude exports get their own exporter units ("BALTIC:RUS", "BLACK:RUS", "KR:RUS"). The importer countries that ban Russian crude (EU27, United Kingdom, United States, Canada; SPEC §4d.7) get their own importer units ("EU_N:ban", ...). Every other unit is a whole region. Each region's supply and demand are split by country, so the tonnes stay the same.

| Symbol | Meaning |
|---|---|
| $i$, $j$ | exporter unit, importer unit |
| $r \in R_{ij}$ | the routes of the regions of $i$ and $j$ (sea routes, bypass pipelines, Central Asian gateways) |
| $S_i$ | baseline crude exports of $i$ |
| $D_j$ | baseline crude imports of $j$ |
| $B_{ij}$ | baseline crude tonnes from $i$ to $j$ (BACI 2024) |
| $b_{ijr}$, $e_{ijr}$ | tonnes from $i$ to $j$ on route $r$: baseline relationship / new or expanded |
| $u_j$ | unserved crude of importer $j$ |
| $c_r$ | route cost per tonne (as in Model F) |
| $\delta$ | switching premium: 9.47 USD/t (2024 mean of the monthly $\lvert\text{Brent} - \text{Dubai}\rvert$ × 7.33 bbl/t) |
| $t_{ij}$ | calibrated cost term of pair $(i, j)$, USD/t, either sign (§3.3) |
| $P_j$ | penalty of $j$ = tonne-weighted mean of the Model F penalties of $j$'s baseline crude pairs |
| $h$ | spare supply: 0 (sensitivity 0.05) |
| $\sigma$ | Panama-eligible share of crude |
| $\mathcal{N}$ | banned pairs: $i$ a Russian unit and $j$ a banning unit |

### 3.2 The crude part of the LP

$$
\min \; \sum_{i,j,r} (c_r + t_{ij})\, b_{ijr} \;+\; \sum_{(i,j) \notin \mathcal{N},\, r} (c_r + t_{ij} + \delta)\, e_{ijr} \;+\; \sum_j P_j\, u_j \quad (+ \text{the other classes, as in Model F})
$$

subject to

$$
\begin{aligned}
&\textstyle\sum_i \sum_r (b_{ijr} + e_{ijr}) + u_j = D_j && \text{for every importer } j \quad [\lambda_j]\
&\textstyle\sum_j \sum_r (b_{ijr} + e_{ijr}) \le S_i (1 + h) && \text{for every exporter } i \quad [-a_i]\
&\textstyle\sum_r b_{ijr} \le B_{ij} && \text{for every baseline pair } (i, j) \quad [-m_{ij}]\
&\textstyle\sum_{r \ni \text{Panama}} (b + e)_{ijr} \le \sigma \sum_r (b + e)_{ijr} && \text{for every pair with a Panama route}\
&e_{ijr} = 0 && \text{for } (i, j) \in \mathcal{N} \text{ (the ban)}\
&\text{every chokepoint, pipeline and gateway capacity row (all classes together)} && [\pi_\ell \ge 0]
\end{aligned}
$$

The dual prices of the rows are in brackets. A banned pair keeps its b-copy ($\le B_{ij}$): BACI 2024 still records Russian crude to Hungary, Slovakia and the Czech Republic (Druzhba pipeline crude, which the EU regulation exempts) and small amounts to the Netherlands and Germany. Pairs $i \to i$ are not allowed (no route; intra-region trade is not in the demand file).

The decomposition of §1 works with **importer units** instead of pairs: $c_j$ = baseline real cost per tonne of $j$'s crude imports (including $\delta$ and $t$), and $x_j + u_j = D_j$ stays fixed, so (a) + (b) + (c) = Δ social cost still holds. $\delta$ and $t$ count as real resource costs.

### 3.3 Calibration of the pair terms $t_{ij}$ (inverse optimization)

Without $t$, Model S does not reproduce the BACI pattern at baseline: some importers buy from a cheaper exporter than the one they really buy from ("S0" in the outputs moves 414.6 Mt, 18.8% of crude). $t_{ij}$ stands for costs the model does not see (term contracts, crude quality, refinery set-up, ownership).

**Optimality conditions.** A feasible LP solution is optimal if there are dual prices with which no variable has a negative reduced cost and every used variable has a reduced cost of 0 (complementary slackness). The capacity prices $\pi_\ell$ are taken from the Model F baseline, which ships exactly the BACI tonnes. Let

$$
\hat c_r = c_r + \sum_{\ell \ni r} \pi_\ell, \qquad
C_{ij} = \begin{cases} \sigma \min_{r \ni \text{Pan.}} \hat c_r + (1-\sigma) \min_{r \not\ni \text{Pan.}} \hat c_r & \text{if the Panama minimum is lower,}\ \min_{r \not\ni \text{Pan.}} \hat c_r & \text{otherwise.} \end{cases}
$$

$C_{ij}$ is the cost of one more tonne from $i$ to $j$ at the baseline prices. Reduced costs:

$$
\bar c(b_{ijr}) = \hat c_r + t_{ij} - \lambda_j + a_i + m_{ij}, \qquad
\bar c(e_{ijr}) = \hat c_r + t_{ij} + \delta - \lambda_j + a_i, \qquad
\bar c(u_j) = P_j - \lambda_j .
$$

**Inverse LP.** With a margin $\varepsilon$ = 0.01 USD/t (`ASSUMPTION`, `switching.calibration.margin_usd_per_t`), so that every unused option is strictly dearer and the BACI pattern is the only optimal pattern:

$$
\begin{aligned}
\min_{t, \lambda, a, m} \;& \textstyle\sum_{ij} \lvert t_{ij} \rvert \
\text{s.t. } & \lambda_j - a_i - t_{ij} - m_{ij} = C_{ij} && \text{if } B_{ij} > 0 \quad (b \text{ used: reduced cost } 0)\
& \lambda_j - a_i - t_{ij} \le C_{ij} + \delta - \varepsilon && \text{if } B_{ij} = 0 \text{ and } (i,j) \notin \mathcal{N} \quad (e \text{ unused})\
& 0 \le m_{ij} \le \max(\delta - \varepsilon, 0) && (e \text{ of a baseline pair unused})\
& \lambda_j \le P_j - \varepsilon && (u_j = 0)\
& a_i \ge 0; \;\; a_i = 0 \text{ if } h > 0 && (\text{the supply row binds only without spare supply})
\end{aligned}
$$

$\lvert t \rvert$ is linearised as $t = t^+ - t^-$ with $t^\pm \ge 0$. A banned new pair has no e-copy, so it needs no condition. $\delta$ still applies only to new or expanded flows. The terms are fitted once at baseline (2024 data) and kept fixed in every scenario, so validation B stays out-of-sample; in the sensitivity runs ($\delta$ × 0, × 2, supply +5%) they are fitted again.

**Results** (`outputs/tables/switching_calibration*.csv`): 274 of 1,123 unit pairs get a nonzero term (239 baseline pairs, 35 new pairs); $\sum \lvert t \rvert$ = 2,640 USD/t; the tonne-weighted mean $\lvert t \rvert$ on baseline pairs is 2.55 USD/t; 20.2% of baseline tonnes have $\lvert t \rvert$ > 5 USD/t. With the terms, Model S reproduces the BACI pattern exactly (0 Mt moved).

**Caveats.** (i) With $\delta = 0$ the pattern is optimal but not unique ($b$ and $e$ then cost the same), and the solver returns another optimum. (ii) The minimum-$\sum\lvert t\rvert$ solution itself need not be unique. (iii) The largest terms sit on tiny pairs with unusual values per tonne. (iv) The prices $\pi$ come from Model F, not from a joint fit.
