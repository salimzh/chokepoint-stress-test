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

## 3. Supplier switching for crude oil: Model S (Phase 4d)

Code: [src/switching.py](../src/switching.py). Model F = the model of Phases 3–4c (fixed bilateral demand).

Notation (crude oil, HS 2709, scaled by s):

| Symbol | Meaning |
|---|---|
| S_i | baseline crude exports of exporter region i |
| D_j | baseline crude imports of importer region j |
| B_ij | baseline crude tonnes from i to j (BACI) |
| b_ijr, e_ijr | tonnes from i to j on route r: baseline relationship / new or expanded |
| u_j | unserved crude of importer j |
| c_ijr | route cost per tonne (as in Model F) |
| δ | switching premium per tonne (9.47 USD/t: 2024 mean of monthly \|Brent − Dubai\| × 7.33 bbl/t) |
| P_j | penalty of importer j = tonne-weighted mean of the Model F penalties of j's baseline crude pairs |

The crude part of the LP:

    minimise   Σ c_ijr b_ijr + Σ (c_ijr + δ) e_ijr + Σ P_j u_j     (+ the other classes, as in Model F)
    subject to Σ_i Σ_r (b_ijr + e_ijr) + u_j = D_j              for every importer j
               Σ_j Σ_r (b_ijr + e_ijr) ≤ S_i × (1 + headroom)    for every exporter i   (headroom 0; sensitivity 0.05)
               Σ_r b_ijr ≤ B_ij                                   for every baseline pair (i, j)
               Σ_{r through Panama} (b + e)_ijr ≤ share × Σ_r (b + e)_ijr   for every pair (i, j) with a Panama route
               + every chokepoint, pipeline and gateway capacity row (all classes together)

Pairs i → i are not allowed (no route; intra-region trade is not in the demand file).

The decomposition of §1 works with **importer units** instead of pairs: c_j = baseline real cost per tonne of j's crude imports (including δ on the e-flows), and x_j + u_j = D_j stays fixed, so (a) + (b) + (c) = Δ social cost still holds. δ counts as a real resource cost.

