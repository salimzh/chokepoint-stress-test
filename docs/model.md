# The model: full formulation

This file writes the model down in mathematics. Every formula points to the code that computes it. The parameters and their sources are in [config.yaml](../config.yaml) and [parameters.md](parameters.md); the decisions behind them are in [SPEC.md](../SPEC.md).

There are two models:
- **Model F** (fixed bilateral demand; §1–§10) is the **main model**. Code: [src/model.py](../src/model.py), [src/scenarios.py](../src/scenarios.py), [src/pipelines.py](../src/pipelines.py), [src/gateways.py](../src/gateways.py).
- **Model S** (supplier switching for crude oil; §11) is a **robustness check**. Code: [src/switching.py](../src/switching.py).

How to read it: the model is a **linear program (LP)**, a cost to minimise subject to linear limits. Its unknowns are tonnes per year on each route. All money is in USD per year (2024 prices), all tonnes in tonnes per year.

## 1. Notation

| Symbol | Meaning | Where it comes from |
|---|---|---|
| $k$ | a trade flow: origin region $o$, destination region $d$, commodity class $g$ (liquid bulk, dry bulk, general cargo), and the energy and crude-oil flags | `data/processed/demand.csv` (BACI 2024) |
| $r \in R_k$ | a candidate route of $k$: a sea route, or a route with a bypass pipeline or a Central Asian land gateway | `routes.csv`, `pipelines.py`, `gateways.py` |
| $\ell \in L$ | a capacity row: a chokepoint, a bypass-pipeline group or a Central Asian gateway | `config.yaml` |
| $a_{\ell r}$ | 1 if route $r$ uses row $\ell$, otherwise 0 | searoute passages, route definitions |
| $d_k$ | demand: tonnes of $k$ per year, scaled by $s$ | BACI 2024 × $s$ |
| $v_k$ | value per tonne of $k$ (USD/t) | BACI 2024 |
| $s$ | scale factor (1.2615) | calibrated (§5) |
| $m_g$ | shipping cost of class $g$ per tonne and nautical mile | `costs` (freight rates) |
| $D_r$ | sea distance of route $r$ (nautical miles) | searoute |
| $\tau_r$ | canal tolls on route $r$ (USD/t): Suez 6.79, Panama 11.53 | canal authorities |
| $h$ | holding rate per day (0.025% of the cargo's value) | `ASSUMPTION` |
| $t^{\text{sea}}_r$, $t^{\text{land}}_r$ | days at sea, days on the land leg | distance / speed; TITR transit times |
| $f$ | Panama friction (2.88 USD/t) | calibrated (§5) |
| $p$, $n_r$ | bypass-pipeline tariff (5 USD/t), number of bypass pipelines on $r$ | `ASSUMPTION`, route |
| $w_r$ | land cost of a Central Asian gateway leg (USD/t) | TITR, KazTransOil tariffs (§10) |
| $c_{kr}$ | cost of shipping one tonne of $k$ on route $r$ (USD/t) | §2 |
| $\varphi$ | lost-trade factor (0.5) | `ASSUMPTION` |
| $P_k$ | lost-trade penalty per unserved tonne of $k$ | §3 |
| $\text{Cap}_\ell$ | capacity of row $\ell$ (t/yr) | §5 |
| $\sigma_g$ | share of class $g$ that fits the Panama locks (Neopanamax) | `ASSUMPTION` |
| $x_{kr} \ge 0$ | **unknown:** tonnes of $k$ on route $r$ | LP |
| $u_k \ge 0$ | **unknown:** unserved tonnes of $k$ (trade that is not shipped) | LP |
| $\lambda_k$, $\pi_\ell$, $\mu_k$ | dual prices of the demand, capacity and Panama ship-size rows | LP (§6) |

## 2. Cost of a route

Code: `route_costs()` and `total_cost()` in [src/model.py](../src/model.py).

$$
c_{kr} \;=\; \underbrace{m_g\, D_r}_{\text{shipping}} \;+\; \underbrace{\tau_r}_{\text{tolls}} \;+\; \underbrace{v_k\, h\,\big(t^{\text{sea}}_r + t^{\text{land}}_r\big)}_{\text{holding the cargo}} \;+\; \underbrace{f\,\mathbb{1}[r \ni \text{Panama}]}_{\text{Panama friction}} \;+\; \underbrace{p\, n_r}_{\text{pipelines}} \;+\; \underbrace{w_r}_{\text{land leg}}
$$

- **Holding cost:** while cargo travels, its value is tied up; $h$ = 0.025% per day (about 9% a year).
- **Tolls are transfers.** They move money from shippers to Egypt and Panama but use up nothing. So the model reports both the **shipper cost** $\sum c\,x$ (with tolls) and the **real resource cost** $\sum (c - \tau)\,x$ (without tolls). The LP itself minimises the shipper cost, because shippers pay the tolls.

## 3. Lost-trade penalty

Code: `with_penalty()` in [src/model.py](../src/model.py). A tonne that is not shipped costs

$$
P_k \;=\; \underbrace{\min_{r \in R_k} c^{0}_{kr}}_{c_{\min,k}} \;+\; \varphi\, v_k ,
$$

where $c^{0}$ is the route cost at baseline (all routes open). This is a **revealed-preference floor** (Checkpoint 4c review): a trade seen in 2024 must be worth at least what it costs to deliver, and losing it costs that much plus a share $\varphi$ of its value.

## 4. The LP (Model F)

Code: `lp_matrices()` and `solve()` in [src/model.py](../src/model.py), solved with HiGHS (`scipy.optimize.linprog`).

$$
\begin{aligned}
\min_{x,\,u}\quad & \sum_{k}\sum_{r \in R_k} c_{kr}\, x_{kr} \;+\; \sum_{k} P_k\, u_k \\
\text{s.t.}\quad & \sum_{r \in R_k} x_{kr} + u_k = d_k && \text{for every } k \quad && [\lambda_k] \quad \text{(demand)}\\
& \sum_{k}\sum_{r \in R_k} a_{\ell r}\, x_{kr} \le \text{Cap}_\ell && \text{for every row } \ell && [\pi_\ell] \quad \text{(capacity)}\\
& \sum_{r \in R_k,\; r \ni \text{Panama}} x_{kr} \le \sigma_g\, d_k && \text{for every } k \text{ with a Panama route} && [\mu_k] \quad \text{(ship size)}\\
& x_{kr} \ge 0,\;\; u_k \ge 0 .
\end{aligned}
$$

In words: every flow $k$ must either be shipped on some of its routes or be counted as unserved. All classes share the capacity of each chokepoint, pipeline and gateway. Only the share $\sigma_g$ of a class that fits the Panama locks may use Panama (a VLCC tanker or a Capesize bulk carrier cannot). Demand is fixed: the model does not let prices change what is traded.

One extra row is used only in the Central Asian scenarios S3, S5 and S5-full: the dry bulk on the Russian rail gateways is limited to 3% of the gateway's capacity (the 2026 restriction).

## 5. Capacities and calibration

Code: `capacities()`, `calibrate()` in [src/model.py](../src/model.py); `capacity()` in [src/pipelines.py](../src/pipelines.py) and [src/gateways.py](../src/gateways.py).

**Chokepoints.** With $q_{99}$ the 99th percentile of PortWatch daily cargo tonnes from 2019-01-01 to 2023-10-31:

$$
\text{Cap}_c = q_{99}\big(\text{daily tonnes}_c\big) \times 365 .
$$

**Bypass pipelines:** EIA capacity in barrels per day × 365 / 7.33 barrels per tonne. **Central Asian gateways:** sourced capacities (CPC, BTC) or observed 2025 flows × a headroom (§10).

**Scale factor $s$.** BACI counts goods traded; PortWatch counts cargo on ships passing a strait. One factor makes them agree on the three chokepoints used for calibration:

$$
s \;=\; \frac{\text{observed tonnes through Malacca + Suez + Panama}}{\text{modeled tonnes through Malacca + Suez + Panama}} .
$$

Pipeline and gateway capacities do not grow with $s$, so $s$ is found by repeating $s \leftarrow s \times \text{observed} / \text{modeled}(s)$ until it stops changing.

**Panama friction $f$** (waiting, slot reservation, draft limits) is chosen so that the modeled baseline Panama flow equals the observed flow (bisection on $f$). Both $s$ and $f$ use the pre-crisis baseline only, so the 2024 and 2026 disruptions are **out-of-sample** tests.

## 6. Duality: what the shadow prices mean

Every LP has a twin, the **dual LP**, whose unknowns are prices, one per row. Code: `solve()` reads them from HiGHS (`result.ineqlin.marginals`).

$$
\begin{aligned}
\max_{\lambda,\,\pi,\,\mu}\quad & \sum_k d_k\,\lambda_k \;-\; \sum_\ell \text{Cap}_\ell\, \pi_\ell \;-\; \sum_k \sigma_g d_k\, \mu_k \\
\text{s.t.}\quad & \lambda_k \;\le\; c_{kr} + \sum_\ell a_{\ell r}\,\pi_\ell + \mathbb{1}[r \ni \text{Panama}]\,\mu_k && \text{for every route } r \text{ of } k\\
& \lambda_k \;\le\; P_k && \text{for every } k\\
& \pi_\ell \ge 0,\;\; \mu_k \ge 0,\;\; \lambda_k \text{ free.}
\end{aligned}
$$

**Strong duality:** at the optimum both LPs have the same value, so the total cost can be read as "demand × delivered price minus the rent of the scarce capacity".

**Shadow price of a capacity row.** $\pi_\ell$ is what one more tonne of yearly capacity at $\ell$ would save:

$$
\pi_\ell \;=\; -\,\frac{\partial z^*}{\partial\, \text{Cap}_\ell} \;\ge\; 0 \qquad (z^* = \text{optimal total cost}).
$$

scipy reports the derivative itself (a number $\le 0$ for a "$\le$" row of a minimisation), so the code sets shadow price = −marginal.

**Complementary slackness** says how the prices and the flows fit together:
- $\pi_\ell > 0$ only if row $\ell$ is full (binding). A chokepoint with spare room has shadow price 0.
- A route is used ($x_{kr} > 0$) only if its **full price** $c_{kr} + \sum_\ell a_{\ell r}\pi_\ell + \mu_k$ equals $\lambda_k$. So every route that $k$ uses costs the same once the scarce capacity is priced in. A full chokepoint gets a price just high enough to push the marginal tonne onto its next-best route.
- Trade is unserved ($u_k > 0$) only if $\lambda_k = P_k$: delivering one more tonne would cost as much as losing it.

So $\lambda_k$ is the cost of delivering one more tonne of $k$, and $\pi_\ell$ is a **rent per tonne**: when the chokepoint binds, it equals the difference between the full price of the marginal tonne's best alternative and its cost through the chokepoint. The shadow price of a closed chokepoint (capacity 0) can be very large: it is the saving of the first tonne let through, i.e. up to the penalty minus the route cost.

The shadow prices of the Central Asian gateways (e.g. BTC with the Bosporus closed) are read the same way: the value of one more tonne of gateway capacity, "the value of insurance".

## 7. Value curves

Code: `value_curves()` and `steepness()` in [src/scenarios.py](../src/scenarios.py). For each chokepoint $c$, the capacity is lowered from 100% to 0% of $\text{Cap}_c$ in 10% steps, $\kappa \in \{1, 0.9, \dots, 0\}$, all other capacities unchanged:

$$
V_c(\kappa) \;=\; z^*\big(\text{Cap}_c = \kappa\, \text{Cap}^0_c\big) \;-\; z^*_{\text{baseline}} .
$$

Properties (from LP theory; the right-hand side of one row changes):
- $V_c$ is **piecewise linear and convex** in the capacity, and it **rises** as the capacity falls.
- Its **slope** is the shadow price: $\dfrac{dV_c}{d\,\text{Cap}_c} = -\pi_c$. Each linear piece is a range of capacity in which the same set of routes is used.
- The **closure cost is the area under the shadow-price curve**:

$$
V_c(0) \;=\; \int_{0}^{\text{Cap}^0_c} \pi_c(y)\, dy .
$$

How to read a curve:
- **Flat at the top** ($\pi_c = 0$): the chokepoint has spare room, and losing some capacity costs nothing. `binds_from_share` is the largest step at which $\pi_c > 0$.
- **Steepness**: the shadow price at 80%, 50% and 20% of capacity (`value_curves_steepness.csv`). A curve that stays low until near 0 belongs to a chokepoint with cheap alternatives (substitutable). A curve that rises steeply (e.g. Hormuz: 282.6 USD/t at 50%, 311.5 USD/t at 20%) belongs to one whose trade has no alternative except being lost (non-substitutable).

## 8. Scenarios, and splitting the cost of a scenario

Code: `parts()` in [src/scenarios.py](../src/scenarios.py).

**Scenarios** change only capacities:
- a **closure** sets $\text{Cap}_c = 0$;
- a **validation** caps a chokepoint at its observed change. Relative method (main): $\text{Cap}_c = x^{\text{base}}_c\,(1 + \Delta^{\text{obs}}_c)$, the model's own baseline flow times the observed change against the 2019-01 to 2023-10 mean. Absolute method (robustness): the observed tonnes in the window. Every chokepoint whose observed change is beyond ±20% is capped too, except the compared ones (Suez, the Cape, the Southeast Asian straits).

**What is split.** A scenario changes the **social cost**:

$$
\Delta\,\text{social cost} \;=\; \Delta\,\text{real resource cost} \;+\; \Delta\,\text{lost trade}
\;=\; \Delta \sum_{k,r} (c_{kr} - \tau_r)\, x_{kr} \;+\; \Delta \sum_k P_k\, u_k .
$$

**The three parts.** For each flow $k$, let $X_k = \sum_r x_{kr}$ be its shipped tonnes, $R_k = \sum_r (c_{kr} - \tau_r)\, x_{kr}$ their real cost and $\bar c_k = R^{\text{base}}_k / X^{\text{base}}_k$ the baseline real cost per tonne. Demand is fixed, so $X_k + u_k = d_k$ in both solutions: every tonne that stops being shipped becomes unserved.

$$
\begin{aligned}
\text{(a) rerouting cost} &= \sum_k \big( R^{\text{scen}}_k - \bar c_k\, X^{\text{scen}}_k \big) && \text{extra real cost of the tonnes still shipped}\\
\text{(b) lost trade} &= \sum_k P_k \big( u^{\text{scen}}_k - u^{\text{base}}_k \big) && \text{penalty for the tonnes no longer shipped}\\
\text{(c) saved shipping} &= -\sum_k \bar c_k \big( X^{\text{base}}_k - X^{\text{scen}}_k \big) && \text{their baseline shipping, no longer paid } (\le 0)
\end{aligned}
$$

and (a) + (b) + (c) = Δ social cost exactly.

**Net lost trade** = (b) + (c). When a tonne is lost, the world loses its value but also stops paying for shipping it. With the penalty floor, for a flow shipped on its cheapest route at baseline, net lost trade per tonne = toll of the cheapest route + $\varphi\, v_k$. Then

$$
\Delta\,\text{social cost} = \text{rerouting cost} + \text{net lost trade}.
$$

**Substitutability index** (the lost-trade share):

$$
I \;=\; \frac{\text{net lost trade}}{\Delta\,\text{social cost}} \in [0, 1].
$$

- $I = 0$: the whole cost is rerouting; the trade finds another route (**substitutable**). $I = 1$: the whole cost is lost trade (**non-substitutable**). The class is non-substitutable when $I > 0.5$.
- **Borderline:** $0.45 \le I \le 0.55$. Such results are flagged (`borderline`) in every table, because a small change in the inputs could flip the class.
- **Empty:** when Δ social cost < 1 million USD (the scenario changes almost nothing, or makes the world better off, e.g. a policy run).
- **Clipping:** $I$ is clipped to [0, 1] and flagged (`index_clipped`) when the raw value is outside [−0.01, 1.01]. This happens when rows already bind at baseline (the Central Asian gateways): a closure can free room on such a row, so that trade unserved at baseline is shipped (net lost trade < 0) or shipped more cheaply (rerouting < 0).

**Example: Hormuz closed** (Model F, `closure_value.csv`):

| Part | bn USD/yr |
|---|---|
| (a) rerouting cost | 1.33 |
| (b) lost trade | 599.75 |
| (c) saved shipping | −21.15 |
| net lost trade = (b) + (c) | 578.60 |
| Δ social cost = (a) + net lost trade | 579.93 |
| $I$ = 578.60 / 579.93 | 0.998 → 100%, non-substitutable |

Without netting, lost trade alone (599.75) would be larger than the whole social cost (579.93), and the share would be above 100%.

## 9. Country incidence

Code: `incidence()` in [src/scenarios.py](../src/scenarios.py). The cost change of flow $k$ is $\Delta_k = \Delta\big(\sum_r c_{kr}\,x_{kr} + P_k\,u_k\big)$. It is shared 50/50 between exporters and importers, and within each side by the countries' shares $\omega$ of the flow's BACI value:

$$
\text{cost}_i \;=\; 0.5 \sum_k \Delta_k\, \omega^{\text{exp}}_{ik} \;+\; 0.5 \sum_k \Delta_k\, \omega^{\text{imp}}_{ik} \;+\; \text{toll revenue lost by } i ,
$$

where the last term applies to Egypt (Suez) and Panama only. The tables report $\text{cost}_i$ and $100 \times \text{cost}_i / \text{GDP}_i$.

## 10. Central Asian gateways (Phase 4c)

Code: [src/gateways.py](../src/gateways.py). Kazakhstan, Uzbekistan, Kyrgyzstan, Tajikistan, Turkmenistan and Armenia are inland nodes. A gateway route is a land leg to a port plus an existing sea route from that port's region. Each gateway is a capacity row (§4), with its own shadow price.

**Land cost** $w_r$:
- Rail: TITR rate per tonne-km × km + port handling (19.80 USD/t). On the Caspian leg the rate counts $1/0.775$ times, because ships load only 75–80%.
- Pipelines (CPC, Atyrau–Samara, BTC; Kazakh crude only): KazTransOil tariff per tonne-km × km.

**Holding cost on the land leg** (Checkpoint 4c review), in §2 as $t^{\text{land}}_r$:

| Land leg | Land days $t^{\text{land}}_r$ |
|---|---|
| Rail with a TITR transit time (Zhana-Karagandy → Poti 17, Kulsary → Poti 9, Zhana-Karagandy → Erzurum 9) | the TITR days (+ km / 261.2 for the Erzurum → Mersin extension) |
| Other rail legs | km / 261.2 km per day (TITR table: 21,937 km in 84 days; `ASSUMPTION`) |
| Pipelines | 0 (`ASSUMPTION`, as for the bypass pipelines) |

**Capacities:** CPC 72.5 Mt and BTC 2.2 Mt are sourced. The Middle Corridor is 4.5 Mt, its 2024 peak. The others are observed 2025 flows × a headroom (`ASSUMPTION`, sensitivity ×1.0 to ×2.0). At baseline several gateways bind, so 11.83 Mt of Central Asian dry bulk is unserved: a result that depends on the headroom (0.02 Mt with headroom ×2).

## 11. Supplier switching for crude oil: Model S (robustness check)

Code: [src/switching.py](../src/switching.py). In Model F a Japanese refinery that bought Gulf crude cannot buy American crude when Hormuz closes. In Model S, for crude oil (HS 2709) only, every importer may buy from any exporter. Every other class keeps Model F exactly. Model S uses Model F's $s$ and $f$.

### 11.1 Units

Russia's crude exports get their own exporter units ("BALTIC:RUS", "BLACK:RUS", "KR:RUS"). The importer countries that ban Russian crude (EU27, United Kingdom, United States, Canada; SPEC §4d.7) get their own importer units ("EU_N:ban", ...). Every other unit is a whole region. Each region's supply and demand are split by country, so the tonnes stay the same.

The ban follows the country of **origin** (BACI exporter = Russia). Kazakh crude shipped through the CPC pipeline and loaded at Novorossiysk is of Kazakh origin. It belongs to the unit INL_KAZ and is never banned. This matches the US ban (OFAC FAQ 1020) and the EU ban (Art. 3m(3)(c) of Regulation 833/2014, which also requires a non-Russian owner, not modeled); for the UK it is uncertain (SPEC §4d.7). Test: `test_sanctions_spare_kazakh_cpc_crude`.

| Symbol | Meaning |
|---|---|
| $i$, $j$ | exporter unit, importer unit |
| $r \in R_{ij}$ | the routes of the regions of $i$ and $j$ |
| $S_i$ | baseline crude exports of $i$ |
| $D_j$ | baseline crude imports of $j$ |
| $B_{ij}$ | baseline crude tonnes from $i$ to $j$ (BACI 2024) |
| $b_{ijr}$, $e_{ijr}$ | tonnes from $i$ to $j$ on route $r$: baseline relationship / new or expanded |
| $u_j$ | unserved crude of importer $j$ |
| $\delta$ | switching premium: 9.47 USD/t (2024 mean of the monthly $\lvert\text{Brent} - \text{Dubai}\rvert$ × 7.33 bbl/t) |
| $t_{ij}$ | calibrated cost term of pair $(i, j)$, USD/t, either sign (§11.3) |
| $P_j$ | penalty of $j$ = tonne-weighted mean of the Model F penalties of $j$'s baseline crude flows |
| $h_S$ | spare supply: 0 (sensitivity 0.05) |
| $\sigma$ | Panama-eligible share of crude |
| $\mathcal{N}$ | banned pairs: $i$ a Russian unit and $j$ a banning unit |

### 11.2 The crude part of the LP

$$
\min \; \sum_{i,j,r} (c_r + t_{ij})\, b_{ijr} \;+\; \sum_{(i,j) \notin \mathcal{N},\, r} (c_r + t_{ij} + \delta)\, e_{ijr} \;+\; \sum_j P_j\, u_j \quad (+ \text{the other classes, as in Model F})
$$

subject to

$$
\begin{aligned}
&\textstyle\sum_i \sum_r (b_{ijr} + e_{ijr}) + u_j = D_j && \text{for every importer } j \quad [\lambda_j]\\
&\textstyle\sum_j \sum_r (b_{ijr} + e_{ijr}) \le S_i (1 + h_S) && \text{for every exporter } i \quad [-a_i]\\
&\textstyle\sum_r b_{ijr} \le B_{ij} && \text{for every baseline pair } (i, j) \quad [-m_{ij}]\\
&\textstyle\sum_{r \ni \text{Panama}} (b + e)_{ijr} \le \sigma \sum_r (b + e)_{ijr} && \text{for every pair with a Panama route}\\
&e_{ijr} = 0 && \text{for } (i, j) \in \mathcal{N} \text{ (the ban)}\\
&\text{every chokepoint, pipeline and gateway capacity row (all classes together)} && [\pi_\ell \ge 0]
\end{aligned}
$$

The dual prices are in brackets. A banned pair keeps its b-copy ($\le B_{ij}$): BACI 2024 still records Russian crude to Hungary, Slovakia and the Czech Republic (Druzhba pipeline crude, which the EU regulation exempts) and small amounts to the Netherlands and Germany. Pairs $i \to i$ are not allowed.

The decomposition of §8 works with **importer units** instead of flows: $\bar c_j$ = baseline real cost per tonne of $j$'s crude imports (including $\delta$ and $t$), and $X_j + u_j = D_j$ stays fixed, so (a) + (b) + (c) = Δ social cost still holds. $\delta$ and $t$ count as real resource costs.

### 11.3 Calibration of the pair terms $t_{ij}$ (inverse optimization)

Without $t$, Model S does not reproduce the BACI pattern at baseline: some importers buy from a cheaper exporter than the one they really buy from ("S0" in the outputs moves 414.6 Mt, 18.8% of crude). $t_{ij}$ stands for costs the model does not see (term contracts, crude quality, refinery set-up, ownership).

**Optimality conditions.** By §6, a feasible plan is optimal if there are dual prices with which no variable has a negative reduced cost and every used variable has a reduced cost of 0 (complementary slackness). The capacity prices $\pi_\ell$ are taken from the Model F baseline, which ships exactly the BACI tonnes. Let

$$
\hat c_r = c_r + \sum_{\ell} a_{\ell r}\,\pi_\ell, \qquad
C_{ij} = \begin{cases} \sigma \min_{r \ni \text{Pan.}} \hat c_r + (1-\sigma) \min_{r \not\ni \text{Pan.}} \hat c_r & \text{if the Panama minimum is lower,}\\ \min_{r \not\ni \text{Pan.}} \hat c_r & \text{otherwise.} \end{cases}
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
\min_{t, \lambda, a, m} \;& \textstyle\sum_{ij} \lvert t_{ij} \rvert \\
\text{s.t. } & \lambda_j - a_i - t_{ij} - m_{ij} = C_{ij} && \text{if } B_{ij} > 0 \quad (b \text{ used: reduced cost } 0)\\
& \lambda_j - a_i - t_{ij} \le C_{ij} + \delta - \varepsilon && \text{if } B_{ij} = 0 \text{ and } (i,j) \notin \mathcal{N} \quad (e \text{ unused})\\
& 0 \le m_{ij} \le \max(\delta - \varepsilon, 0) && (e \text{ of a baseline pair unused})\\
& \lambda_j \le P_j - \varepsilon && (u_j = 0)\\
& a_i \ge 0; \;\; a_i = 0 \text{ if } h_S > 0 && (\text{the supply row binds only without spare supply})
\end{aligned}
$$

$\lvert t \rvert$ is linearised as $t = t^+ - t^-$ with $t^\pm \ge 0$. A banned new pair has no e-copy, so it needs no condition. $\delta$ still applies only to new or expanded flows. The terms are fitted once at baseline (2024 data) and kept fixed in every scenario, so validation B stays out-of-sample; in the sensitivity runs ($\delta$ × 0, × 2, supply +5%) they are fitted again.

**Results** (`outputs/tables/switching_calibration*.csv`): 274 of 1,123 unit pairs get a nonzero term (239 baseline pairs, 35 new pairs); $\sum \lvert t \rvert$ = 2,640 USD/t; the tonne-weighted mean $\lvert t \rvert$ on baseline pairs is 2.55 USD/t; 20.2% of baseline tonnes have $\lvert t \rvert$ > 5 USD/t. With the terms, Model S reproduces the BACI pattern exactly (0 Mt moved).

**Caveats** (kept and reported as they are, Checkpoint 5 answers). (i) **Degeneracy at $\delta = 0$:** the b-copy and the e-copy of a pair then cost the same, so the LP has multiple optimal solutions. The 2024 pattern is optimal but not unique, and the solver returns another optimum (1,411 Mt changes supplier at baseline in the δ × 0 run). (ii) The minimum-$\sum\lvert t\rvert$ solution itself need not be unique. (iii) **Tiny pairs:** the largest terms (−300 to −41 USD/t) sit on 10 pairs with less than 100 t each (together less than 0.001 Mt), which have unusual values per tonne. Weighted by tonnes the terms are small: mean $\lvert t\rvert$ 2.55 USD/t, 20.2% of baseline tonnes with $\lvert t\rvert$ > 5, at most 18.71 USD/t on the 185 pairs with at least 1 Mt. (iv) The prices $\pi$ come from Model F, not from a joint fit.
