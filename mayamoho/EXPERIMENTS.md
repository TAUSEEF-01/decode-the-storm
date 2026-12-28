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
| 21 | Where are points lost? | 22 | Per map: 134 on orders above 7.5 kg, 48 freshness, 47 no drone in time, 36 refused with a ready drone, 13 late | Showed where to look |
| 22 | **One ready drone per class and hub stays picky, further ones get cheaper** | 25 | **+5.9 +- 1.9**, and the worst CPU time halved | **Kept** |
| 23 | The same, also weighing other classes, hub demand or landing drones | 25-39 | -2.1 to +0 | Rejected |
| 24 | Use leftover speed of the last flight tick towards the next stop | 32 | +2.3 +- 1.8 | Kept |
| 25 | Send surplus drones to hubs without one | 39 | -1.3 +- 1.8 | Rejected |
| 26 | Airborne drones may use their reserve | 39 | +0.6 +- 1.4, removes a crash | Kept for safety |
| 27 | Waiting drones stand on the side of the hub where orders usually go | 39 | +2.0 +- 2.2 | Kept, weak evidence |
| 28 | 2.5 times more search, shorter queues | 39 | +0.6 and -2.1 | Rejected. The search has converged |
| 29 | Three HEAVYs instead of one or two | 12 heavy maps | **+37.5 +- 5.4**. Few pads -22, small budget -14, long hauls -12 | Led to row 30 |
| 30 | **Heavy fleet only with 7+ pads, budget 980+ and hubs on all sides** | 28 new | **+10.0 +- 5.1**. Heavy maps +36.7, copies of pub_01 +7.1 and pub_02 +8.9, island maps -4.8 | **Kept**, although the real pub_01 loses 16 |
| 31 | **Exam**: 28 maps generated after the bot was final, against `e3152ed` | 28 | **+23.3 +- 5.0**, ahead on all 7 types, 1 crash | **Released** |
| 32 | 20 edge-case maps (hurricane wind, all hubs dark, zone over a hub, ...) | 20 | 0 crashes, 0 invalid actions, 1 NFZ hit | Safe |
| 33 | Highest score any bot could reach (`tools/ceiling.py`): unlimited drones, instant departure, no hazards | 4 public | 921, 909, 888, 896. Official formula about 899 | A real fleet of about ten drones cannot reach 900 |
| 34 | HEAVY time 30-40% cheaper, a discount for HEAVYs on light orders, both | 32 | -1.4, +0.2, -3.3 | Rejected |
| 35 | Heavy fleet already from 6 pads and budget 950 | 21 | Heavy maps +28 to +42, blackout maps about -7 with worse worst cases | Rejected |
| 36 | **Final run of the submission file on all 98 simulated hidden maps** (`dev` 28, `val` 28, `vault` 42) | 98 | Average 664.4. `dev` 636.9, `val` 639.8, `vault` 616.3 by the official formula. Simulated Private Final 640 (likely range 621-658). 0 crashes, 0 invalid actions, 4 NFZ hits, at most 15.7 s CPU. `dev` and `val` were used during design, so `exam` in row 31 is the cleaner test | Final |
| 37 | **Both teammates' work combined**: row 36 plus exact delivery drain, no planned closure crossings and a 15% discount for HEAVYs on light orders (`ae5b05b`) | 60 | +1.7 +- 1.8 over row 36, `exam` 618.2 to 633.1, crashes 1 to 0. `ae5b05b` alone: public 681.0 but `exam` 623.1 | **Submitted** |

## Tournament of all versions

Same 32 maps for everyone: 4 public and 28 exam maps. Differences of about 3 points in the average are noise.

| Version | Average | Public final | Exam final | Simulated Private Final | Crashes | NFZ hits |
|:--|:-:|:-:|:-:|:-:|:-:|:-:|
| Final, HEAVYs avoid light orders | 665.2 | 669.7 | 627.2 | 633 | 0 | 0 |
| **Final: joint planner, crowd pricing, fleet by conditions** | 665.0 | 675.5 | 618.2 | 631 | 1 | 0 |
| Final without the fleet rule | 663.9 | 678.5 | 616.9 | 629 | 1 | 0 |
| Final, HEAVY time 30% cheaper | 663.5 | 663.3 | 624.5 | 630 | 0 | 0 |
| Final, both | 661.6 | 665.6 | 622.8 | 627 | 0 | 2 |
| As above, without leaning towards demand | 659.3 | 677.0 | 618.9 | 624 | 0 | 7 |
| Joint planner with blackout fix | 655.8 | 663.7 | 614.0 | 623 | 0 | 0 |
| Best single trip per drone | 643.5 | 663.8 | 598.1 | 610 | 0 | 0 |

## Bugs found by tests and traces

| Bug | How it showed | Fix |
|:--|:--|:--|
| Cargo listed twice when a recon scan was queued behind a loaded trip | Test `no_order_is_planned_twice` | Only the first trip can hold cargo. +1.9 +- 1.5 points |
| Empty `LOAD` when a trip lost its orders and kept only a scan | 1 invalid action in 46 maps | Such a trip becomes a plain scan |
| Emergency flight back through a storm with 1 unit of battery to spare | 1 crash in about 100 runs | Prefer a comfortable margin, or hover until the storm has passed |
| Good plan abandoned in mid-flight because the safety reserve shrank a little, then a heavy flight home | 1 crash, traced tick by tick | Full reserve to leave a hub, a small one in the air |

## Known open problem

On one exam map a HEAVY crashed 0.3 battery units short, already inside the dock circle: a surging storm sat on the only hub
in reach for more than 20 ticks. Letting it wait longer outside did not help.
