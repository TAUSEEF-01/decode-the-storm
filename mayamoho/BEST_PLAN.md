# Best plan: both plans merged

Deadline **23:00 BD, 28 Dec 2026**. Submission file `DD-2026-8516CE15.py`, GitHub link, public video link.
This replaces [PLAN_A.md](PLAN_A.md). Evidence for every decision is in [EXPERIMENTS.md](EXPERIMENTS.md).

## What came from which plan

| Topic | Teammate's plan and bot | My plan | Merged choice |
|:--|:--|:--|:--|
| Flight model | Exact, tested, handles wind, storms and closures | Same design, not yet built | **Teammate's** |
| Safety | Every trip must get home; fallback on errors | Same, plus fail the tests if the fallback is ever used | Both |
| Deciding trips | Best single trip per drone, then share out the orders | Queue of trips per drone, planned for the whole fleet together | **Mine**: +11.3 +- 2.8 points per map on untouched maps |
| Recon, recharge stops | Built and working | Planned | Teammate's logic, inside the joint planner |
| Test maps | 84 maps, one generator | 98 maps + 20 clones, checked against the public maps | **Both**, so we do not overfit to one author's assumptions |
| Statistics | Paired comparison with standard errors | Same, plus a simulated Private Final and a vault opened once | Both |
| Relay between drones | Tried as an idea, not built | Last priority | Not built: too little to gain |

## Result

| | Starter | Teammate's bot `e3152ed` | Final bot |
|:--|:-:|:-:|:-:|
| 4 public maps, official formula | 151.5 | 663.8 | **675.5** |
| 28 exam maps nobody had seen, average | 193.3 | 638.1 | **661.4** (+23.3 +- 5.0) |
| Crashes on the exam maps | 215 | 0 | 1 |

A version that sees every future order averages 727 on the public maps, with an earlier build of the planner and about ten
times the CPU. The final bot averages 690. The exam maps are our own guess at the hidden ones, so the real score may differ.

## Approach

1. Think like a dispatcher: which jobs should the fleet do, and which should it leave?
2. Look for wrong behaviour in replays and failure reports. Tuning numbers gave almost nothing.
3. Accept a change only if it wins on maps it was not designed on, even when a public map loses points.
4. Keep failed ideas in [EXPERIMENTS.md](EXPERIMENTS.md).
