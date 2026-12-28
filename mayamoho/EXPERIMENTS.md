# Experiment log (branch `mayamoho/bot`)

## Safety and scheduling review on `sifat/repository-improvements`

The baseline is the joint planner at `de21560`. The updated version checks delivery drain separately from flight drain, rejects known closure crossings on routine trips and preserves exact departure times when closures are visible. It caps the time price for fleets of one or two drones and discounts light orders by 15% when a Heavy bids before loading.

| Set | Maps | Previous final | Updated final | Previous → updated NFZ violations |
|---|---:|---:|---:|---:|
| Public | 4 | 676.98 | 681.00 | 0 → 0 |
| Development | 28 | 629.32 | 634.42 | 0 → 0 |
| Validation | 28 | 637.22 | 631.14 | 6 → 0 |
| Held out | 28 | 618.93 | 620.47 | 1 → 0 |

Each set uses 70% mean and 30% minimum. Both builds had zero crashes, invalid actions and planner errors on these 88 maps. On the 56 validation and held-out maps the paired mean change was −0.2 ± 1.4 points per map (standard error). The safety improvement is measurable. The score difference falls within the observed variation.

Frontier Relay rose from 635.20 to 645.26. The planner delivered 74 of 75 completed orders on time, up from 73 of 77. Heavy-only deliveries stayed at 6 of 34. Across all public maps the number of deliveries fell from 390 to 380.

| Alternative | Public final | Development final |
|---|---:|---:|
| Safety changes with the original Heavy bids | 678.9 | 630.5 |
| Credit an airborne drone for the full cost of returning home | 667.5 | 631.9 |
| Full return credit plus 15% light-order discount | 669.7 | 634.6 |
| Discount only trips composed entirely of light orders | 676.6 | 635.0 |
| Discount each light order by 15% for a Heavy | 681.0 | 634.4 |

We chose the last variant for its balance of public and development scores. All alternatives kept the same fleet draft. A separate baseline experiment replacing one Scout and one Runner with an extra Heavy scored 658.61 on public maps.

## Earlier planner experiments

Every row compares two bots on the **same** maps. "Change" is the average gain in points per map with its
standard error. Anything smaller than about twice the standard error is treated as noise. Failed ideas are kept on purpose.

Maps: 4 public, 98 simulated hidden maps of our own (28 `dev`, 28 `val`, 42 `vault`), 20 clones of the public maps,
and the 84 maps from the teammate's separate generator (`tune`, `hold`).

## What we learned, in order

| # | Question | Maps | Result | Decision |
|:-:|:--|:-:|:--|:--|
| 1 | Is our map generator realistic? | 24 | Real scores against the clone range: pub_01 690 in 643-725, pub_02 664 in 649-704, pub_03 642 against 604-639, pub_04 631 against 569-596 | Usable. Our maps are slightly harder than reality |
| 2 | Is bot v4 limited by its settings? (time price, search width, fleet mix) | 18 | Changes of -9 to +5 around an average of 644 | No. The decision model is the limit |
| 3 | Lower the time price for the whole fleet when many drones are idle | 25 | -2 to -6 | Rejected |
| 4 | **Joint planner**: every drone gets a queue of trips, all orders compete fleet-wide | 46 | **+11.7 +- 2.6** over the `final-controller` release | **Kept** |
| 5 | Three times more search (60 rounds instead of 20) | 18 | +9.2 against +8.6: no difference | 20 rounds, less CPU |
| 6 | What is knowing the future worth? (diagnosis only) | 11 | 15 ticks ahead about +20, 40 ticks ahead about +30 | Shows the limit of any online bot |
| 7 | The ceiling: every order known from tick 0, about 10x the CPU | 4 | Average 727, final 712 | The released bot averages 676, about 93% of it, without seeing the future |
| 8 | Fleet without RUNNERs | 11 | **-64.7 +- 9.4** | RUNNER is the backbone |
| 9 | Half the budget on HEAVY | 11 | -4.3 +- 3.7 | Rejected |
| 10 | Thinner battery reserve (2 + 2% instead of 5 + 5%) | 11 | +0.3 +- 4.2 | No gain, keep the safer one |
| 11 | A waiting drone slowly accepts cheaper jobs | 14 | **-15.7 to -25.9** on hub-and-spoke maps | Rejected. A ready drone is valuable |
| 12 | Plan around sampled "imagined" future orders | 18 | -3.7 to -7.4, and double the CPU | Rejected |
| 13 | Two other fleet mixes, time price 0.085 and 0.115, a discount for Heavies on light orders | 46 | -3.6 to +1.4 | Flat: the defaults stay. The sweep was stopped here, so recon value, battery price and queue length were not tested |
| 14 | Hub-and-spoke maps only: time price 0.075 and 0.13, more RUNNERs | 22 | All three below the default. Joint planner itself **+13.3 +- 4.0** over the newest release | Defaults stay |
| 15 | Special endgame: no time price and 4x search after tick 205 | 25 | -3.0 to -3.9 | Rejected |
| 16 | **Final check on maps nobody tuned on** (`val` + `hold`), against the newest teammate release `e3152ed` | 56 | **+11.3 +- 2.8**. `val` score 602.9 to 630.2, 0 crashes, 1 NFZ hit | **Released** |
| 17 | Sealed `vault`, opened once by this branch for the first release, against `e3152ed` | 42 | **+13.7 +- 2.6**, ahead on all 7 map types. Simulated Private Final 629 (likely range 609-650) | Confirmed |
| 18 | **Do not land drained at a hub without power** | 28 | **+4.4 +- 3.1**, blackout maps +14.3. Stranded drone-ticks on Cold Chain: 154 to 0 | **Kept** |
| 19 | Expect a queue at busy charging pads | 28 | +0.8 over row 18. Time spent waiting for a pad on Cold Chain: 8.9% to 5.2% | Kept, neutral on average |
| 20 | Rows 18 + 19 against the first release, on newly generated maps (`fresh`) and `hold` | 42 | **+6.4 +- 1.8**, 0 crashes, 3 NFZ hits | **Released** |

## Bugs found by tests and traces

| Bug | How it showed | Fix |
|:--|:--|:--|
| Cargo listed twice when a recon scan was queued behind a loaded trip | Test `no_order_is_planned_twice` | Only the first trip can hold cargo. +1.9 +- 1.5 points |
| Empty `LOAD` when a trip lost its orders and kept only a scan | 1 invalid action in 46 maps | Such a trip becomes a plain scan |
| Emergency flight back through a storm with 1 unit of battery to spare | 1 crash in about 100 runs | Prefer a comfortable margin, or hover until the storm has passed |
