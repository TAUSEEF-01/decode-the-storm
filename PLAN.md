# Decode the Storm | Plan and status

**Start here.** This is the list of problems to solve, with status and evidence. [IMPLEMENTATION.md](IMPLEMENTATION.md) explains how each one is solved, under the same step numbers, and how to change it safely.

**Status:** the controller in [bot.py](bot.py) is built, tested and ready to submit. What remains is the video (step 14) and the upload.

| Map set | Starter | Current bot | Crashes / NFZ hits / invalid |
|---|---:|---:|---|
| 4 public maps, final score | 151.51 | **657.82** | 0 / 0 / 0 |
| 56 synthetic tuning maps | – | 600.0 | 0 / 6 / 0 |
| 28 synthetic held-out maps | 148.24 | **607.22** | 0 / 0 / 0 |

"Final" is `0.70 × average + 0.30 × worst map`, the official formula. Public maps in order: 709.09, 708.20, 667.30, 616.87. The synthetic maps imitate the announced private suite but are our own guess at it. **The private score is unknown.**

## How the bot works, in five sentences

1. Every tick it forecasts wind, storms and no-fly zones, and simulates flights with the engine's own formulas.
2. For each drone it searches multi-stop trips: which orders to load together, in what order to drop them, where to land, and whether to recharge first.
3. A trip is allowed only if the drone can finish it and land with battery to spare.
4. A trip's value is the score points it earns, minus a price for the drone's time and energy. Trips worth less than zero are refused, because a drone that is ready when a critical order appears is worth more.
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

- **Hub-and-spoke maps are the weakest type**, scoring 532–586 on held-out maps against 612 or more for every other type. Far Runner- and Heavy-size orders from the depots mostly expire.
- **Heavy cargo is mostly left behind.** Only the slow, expensive Heavy can carry it, and more Heavies cost more points than they gain.
- Storm surges are announced only 10 ticks ahead and their end is never announced, so long flights can cost more than planned. In 60 maps this led to a few NFZ hits and no crashes.

## Rules for whoever continues

1. Edit only `bot.py`. Never edit `skyfleet/`, `scenarios/`, `run.py` or `viewer/`.
2. Accept a change only if it passes the tests, adds no crashes, and beats the noise in `tools/sweep.py`.
3. Never branch on a map name, hub ID or coordinate.
4. After any edit, rebuild and re-check the submission file (step 13).
5. Add a row to the evidence table, including for ideas that failed.
