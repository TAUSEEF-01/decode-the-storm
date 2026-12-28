# Best plan: both plans merged

This page records the original planning decisions. See the [current submission](README.md) and [updated benchmark results](EXPERIMENTS.md) for the version used in the final replays.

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

## Earlier offline comparison

An earlier offline experiment with all future orders visible from tick 0 and about ten times the CPU averaged **727** on the public maps. The online build at that time averaged 676. These were experimental results. The submitted controller sees only the observations the runner supplies.

| Improvement | Composite gain |
|:--|:-:|
| +10 points on every hidden map (very hard now) | +6 |
| **+10 marks on the video (very possible)** | **+30** |

## Remaining schedule

| BD time | Code | Video |
|:--|:--|:--|
| until 20:30 | Weak map type, last safety work | Teammate reads the script |
| 20:30-20:50 | Freeze, vault run, full checks | Replays ready to record |
| 20:50-22:15 | Bug fixes only | Record and edit |
| 22:15-22:40 | Upload the file | Upload, check the link in a private window |
| 22:40-23:00 | Buffer | Buffer |
