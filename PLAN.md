# Decode the Storm | Plan and status

**Start here.** This is the list of problems to solve, with status and evidence. [IMPLEMENTATION.md](IMPLEMENTATION.md) explains how each one is solved, under the same step numbers, and how to change it safely.

**Release** — [bot.py](bot.py) and [DD-2026-8516CE15.py](release/DD-2026-8516CE15.py) are identical. All 15 tests and the official public self-check passed. Video and upload remain in step 14.

| Map set | Previous bot `efc89e8` | Updated bot | New crashes / NFZ hits / invalid |
|---|---:|---:|---|
| 4 public maps | 657.82 | **663.76** | 0 / 0 / 0 |
| 20 teammate clones | 622.70 | 627.32 | 0 / 0 / 0 |
| 28 teammate development maps | 615.30 | 617.17 | 0 / 0 / 0 |
| 28 teammate validation maps | 598.86 | 602.90 | 0 / 0 / 0 |
| 42 teammate vault maps, opened once after freeze | 594.06 | 592.88 | 0 / 0 / 0 |
| 56 local tuning maps | 599.95 | 600.83 | 0 / 0 / 0 |
| 28 local held-out maps | 607.22 | 609.41 | 0 / 0 / 0 |

Each set uses `0.70 × average + 0.30 × worst map`. The previous bot is the controller at the start of this revision, also saved locally as `work/v12.py`. The original competition starter scored 151.51 on public maps. **The private score is unknown.**

| Public map | Previous | Updated | Change | New deliveries |
|---|---:|---:|---:|---:|
| Valley Ops | 709.09 | 723.21 | +14.12 | 98 |
| Gale Corridor | 708.20 | 687.80 | −20.40 | 102 |
| Cold Chain Surge | 667.30 | 688.60 | +21.30 | 114 |
| Frontier Relay | 616.87 | 623.85 | +6.98 | 73 |

## How the bot works, in five sentences

1. Every tick it forecasts wind, storms and no-fly zones, and simulates flights with the engine's own formulas.
2. For each drone it searches multi-stop trips: which orders to load together, in what order to drop them, where to land, and whether to recharge first.
3. It rejects known NFZ crossings and looks for a safe landing or a survivable final hover.
4. It prices time and energy relative to the drone's alternatives, including the return flight an airborne drone already needs.
5. Trips are assigned so that no two drones chase the same order, then one action per drone is sent and everything is re-planned on the next tick.

## Work queue

- [x] **01** [Reproduce the starter](IMPLEMENTATION.md#step-01): 151.51, with 36 of 37 drones lost.
- [x] **02** [Single-file controller, tests and benchmark](IMPLEMENTATION.md#step-02)
- [x] **03** [Exact flight model](IMPLEMENTATION.md#step-03)
- [x] **04** [Trips that always get home](IMPLEMENTATION.md#step-04)
- [x] **05** [Storm and no-fly-zone routing](IMPLEMENTATION.md#step-05)
- [x] **06** [Charging, blackouts and hub choice](IMPLEMENTATION.md#step-06)
- [x] **07** [Trip value and fleet-wide assignment](IMPLEMENTATION.md#step-07)
- [x] **08** [Fleet draft](IMPLEMENTATION.md#step-08)
- [x] **09** [Multi-order trips and the last ticks](IMPLEMENTATION.md#step-09)
- [x] **10** [Recon](IMPLEMENTATION.md#step-10)
- [x] **11** [Recharge stop while loaded](IMPLEMENTATION.md#step-11). Handing cargo between drones was **not** built.
- [x] **12** [Stress tests and selection](IMPLEMENTATION.md#step-12)
- [x] **13** [Submission file](IMPLEMENTATION.md#step-13): `release/<team_code>.py`, identical to `bot.py`.
- [ ] **14** [Record the video and submit](IMPLEMENTATION.md#step-14): worth **30%** of the final score, and only the team can do it.

## Evidence

### Current revision

| Experiment | Measured result | Decision |
|---|---|---|
| Allow a loaded drone to abandon low-value trips in the scratch draft | Development final 614.20 | Use explicit closure checks so blocked deliveries can trigger rescue |
| Lower the Heavy time price to 70% in that draft | Development final 607.63 | Keep the existing time price |
| Target 30/35/35% of budget for Scout/Runner/Heavy in that draft | Development final 612.76 and one NFZ hit | Keep 40/35/25% |
| Reject NFZ crossings, credit unavoidable return travel and discount delayed pickup bids | Across the 76 open teammate maps, mean change +3.05 ± 1.86 points and NFZ hits fell from 10 to 0 | Keep for safety and improved set scores |
| Increase the bonus for repositioning on long routes | Results varied across the two spoke test sets | Leave the original repositioning rule in place |

The 76-map average improvement is below two standard errors. Across 84 local synthetic maps the average was effectively unchanged and NFZ hits fell from six to zero. The clearest gain is safety. The worst validation score improved from 508.80 to 517.01, while the worst development score slipped from 557.82 to 556.43.

**Final blind check** — The 42 vault maps were compared once after freezing the release. Their mean rose from 639.31 to 639.35, but the minimum fell from 488.48 to 484.43. That reduced the weighted final by 1.18. NFZ hits fell from one to zero. This result was recorded without further tuning. Future blind comparisons need fresh maps.

### Earlier experiments

Each row changes one thing and reports the average change in points per map over the same 60 maps (4 public + 56 tuning), with its standard error. **Treat anything smaller than about twice the standard error as noise.** A single map easily moves by 20 points from a tiny change, so never judge an idea on the four public maps alone.

| Question | Result | Decision |
|---|---|---|
| Force idle drones to take any trip | −15.1 ± 3.3 | Refuse poor trips |
| Refuse even more trips | −9.1 ± 2.8 | Keep the zero threshold |
| Time price 0.085 or 0.12 instead of 0.10 | −6.4 ± 2.6, −3.1 ± 2.1 | Keep 0.10 |
| Scout-heavy fleet, 50/30/20% of budget | −8.4 ± 3.2 | Mixed fleet |
| No Heavies, 60/40/0% | −18.0 ± 4.8 | Keep at least one Heavy |
| Fewer Heavies, 45/40/15% | −8.2 ± 2.4 | 40/35/25% |
| Narrower trip search (4 instead of 8) | −4.8 ± 2.1 | Keep 8 |
| Wider trip search (14) | −1.2 ± 1.3 | Not worth the CPU |
| Withhold credit from orders that can wait | −8.8 ± 3.2 | Removed |
| Fly fully around storms (tangent waypoints) | −5.8 ± 2.1 | Clip storm edges when cheaper |
| Stop on the side of a drop facing the next one | −1.8 ± 2.3 | Removed |
| Move idle drones to busier hubs, everywhere | −1.0 ± 3.0 | Only on lopsided maps |
| The same, on hub-and-spoke and public maps only | +18.7 ± 5.9 | Kept behind a demand test |
| 20% more budget (not allowed, a diagnosis) | +37.7 ± 3.4 | Fleet capacity is the limit |

These comparisons were run on successive versions, so the rows do not add up to a total.

## What changed from the first plan

The first version of this plan had the rules, physics and API right. These strategy points changed once they were measured:

- **Multi-order trips moved from "optional, at most three pairs" to the core of the search.** One `LOAD` takes any number of orders in one tick.
- **Trips are ranked by points minus a time price**, not by points per tick, and claims are rebuilt every tick instead of being stored and expired.
- **Range checks need a margin.** Positions are reported to 3 decimals, so a drone at 25.0003 looks docked. That caused 13 rejected `CHARGE` calls and a crash.
- **"An idle drone should stay put" holds only on balanced maps.** With lopsided demand, moving it helps.
- **Hand-made stress cases were replaced** by 84 generated maps with paired statistics.

## Known weaknesses

- **Hub-and-spoke maps remain difficult.** The four teammate validation cases averaged 563.63. The eight local tuning cases averaged 537.40, down 12.01 from the previous version.
- Only a Heavy can carry orders above 7.5 kg. A larger Heavy fleet can help on cargo-heavy maps while reducing throughput elsewhere.
- A new warning may invalidate a planned route. Rescue prioritizes survival if every reachable hub requires a crossing.

## Rules for whoever continues

1. Edit only `bot.py`. Never edit `skyfleet/`, `scenarios/`, `run.py` or `viewer/`.
2. Accept a change only if it passes the tests, adds no crashes, and beats the noise in `tools/sweep.py`.
3. Never branch on a map name, hub ID or coordinate.
4. After any edit, rebuild and re-check the submission file (step 13).
5. Add a row to the evidence table, including for ideas that failed.
