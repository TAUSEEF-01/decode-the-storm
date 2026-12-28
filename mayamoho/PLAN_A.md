# Decode the Storm: battle plan

Target: top 3 of 40 teams. Status: **draft for approval, nothing built, nothing committed.**
Written 28 Dec 2026, about 18:55 BD. How each part is built is in [IMPLEMENTATION.md](IMPLEMENTATION_A.md).

Labels used here: **[engine]** means read directly in the engine code, **[measured]** means computed from the public maps, **[estimate]** means our judgement and still to be proven.

---

## 1. How the round is won

```text
Composite     = 0.60 * Private Final + 0.10 * Public Final + 3.0 * video mark (0-100)
Private Final = 0.70 * average of 7 hidden maps + 0.30 * worst hidden map
```

| Change | Gain in composite |
| :--- | :---: |
| +10 points on **every** hidden map | +6.0 |
| +10 points on the **worst** hidden map only | +2.4 |
| +10 points on any other single hidden map | +0.6 |
| +10 points on every public map | +1.0 |
| **+5 marks on the video** | **+15.0** |

What follows from this:

1. **The video is worth 300 points.** Five video marks equal 25 points on every hidden map. It gets protected time and an owner from the start, not the last 20 minutes.
2. **The worst map counts four times as much as any other map.** We fix weak maps before polishing strong ones.
3. **A crash, exception or timeout scores 0 on that map.** With 7 maps, one zero costs roughly 40% of the Private Final. Reliability comes before cleverness.
4. **Public maps are only 10%.** They are for debugging and for checking our simulator, not for tuning.

### What one map pays

| Part | Max | What moves it |
| :--- | :---: | :--- |
| Delivery value | 450 | Priority-weighted value delivered, times freshness. Late (grace window) pays half |
| On-time SLA | 250 | Same value, only if delivered by the deadline |
| Energy efficiency | 175 | `eff / (eff + 32)`, once 30% of orders are delivered |
| Safety | 125 | -25 per crash, -6.25 per NFZ tick, -0.5 per invalid action |
| Early bonus | +60 | Fast CRITICAL and URGENT deliveries |

Average points for **one on-time order** [measured], before the early bonus:

| Map | STANDARD | URGENT | CRITICAL |
| :--- | :---: | :---: | :---: |
| pub_01 | 1.9 | 4.7 | 11.8 |
| pub_02 | 1.5 | 3.9 | 9.6 |
| pub_03 | 1.3 | 3.1 | 8.0 |
| pub_04 | 1.9 | 4.7 | 11.6 |

- The same order delivered late pays only **32%** of that (225 instead of 700 per unit of value).
- CRITICAL orders are 19-38% of the orders but **47-69% of the value**.
- One crash costs about as much as 2-3 CRITICAL orders, plus everything that drone would still have delivered.
- Battery is cheap by comparison: 30 units cost about 0.3 points. Energy breaks ties; it does not lead decisions.

---

## 2. What we know

### Constraints that can zero a map

- [ ] One UTF-8 file, `<team_code>.py`, with `class SkyFleetController`
- [ ] `select_fleet` returns a plain `list` (not a tuple), 1-14 drones, within budget, real hub ids
- [ ] `decide` returns a plain `list` every tick
- [ ] Load + draft + init at most 5 s CPU; all `decide` calls at most 30 s CPU; any single tick at most 2 s wall
- [ ] Only allowed imports. **`time` is not allowed**, so the bot cannot watch the clock. Search must be capped by counting iterations
- [ ] No variable named `open`, no `setattr`, no dynamic `getattr`, no `BaseException`
- [ ] Deterministic
- [ ] `skyfleet/` and `scenarios/` stay untouched

### Engine details that give an edge [engine]

| Fact | How we use it |
| :--- | :--- |
| `MOVE` steps toward the target, **then** wind pushes the drone | Aim at `goal - drift` and land exactly on the goal; no wasted ticks in gales |
| Delivery works within 20 units, docking within 25 | Stop at the edge of the circle, saving up to 45 units per round trip |
| One `LOAD` takes any number of orders in one tick | Carry batches; each extra order costs only its detour plus one `DELIVER` tick |
| Perishables decay from the **first load**, not from spawn | Charge first, load last, leave at once |
| A drone may charge while carrying cargo | Long hauls can stop at a middle hub without unloading |
| Pads go to the lowest battery percentage; waiting is free | Predict who gets a pad; send drones to less busy hubs |
| Drones act in draft order | Draft HEAVY first, SCOUT last, so same-tick relays work |
| Hidden-order deadlines start at the **scan** tick | Choose when to scan: when drones are free at the hub that will receive the orders |
| Any drone passing within sensor range triggers a scan | Watch for accidental early scans |
| Battery at 0 while airborne is a crash, even next to a hub | Simulate every flight step before committing to it |
| Hovering costs only 0.6 per tick | On the last trip a drone need not return, only stay above 0 until tick 239 |

### The four public maps [measured]

| | pub_01 | pub_02 | pub_03 | pub_04 |
| :--- | :---: | :---: | :---: | :---: |
| Orders visible + hidden | 145 + 0 | 149 + 6 | 154 + 6 | 137 + 8 |
| Total value | 39,257 | 48,428 | 59,960 | 43,238 |
| CRITICAL share of value | 47% | 51% | 69% | 48% |
| Orders over 7.5 kg (HEAVY only) | 40 | 38 | 19 | 34 |
| Order's hub is also its nearest hub | 84% | 79% | 70% | **34%** |
| Hidden orders' share of value | 0% | 6% | 5% | 10% |
| Starter bot score | 201 | 177 | 216 | 100 |
| Starter bot crashes | 9 | 8 | 9 | 10 |

- Orders arrive at about 0.7 per tick and **stop at about tick 205** on all four maps. The last 35 ticks are a pure endgame.
- pub_04 is a different problem: cargo starts in the west and goes 600-900 units east.
- On all three recon maps, hidden orders sit close to the zone centre and belong to the hub nearest the zone.
- The starter bot's Public Final is **151.5**, mostly because nearly every drone crashes.

### How high can we go?

A rough capacity calculation that ignores deadlines and arrival times gives about 600-650 points for value + SLA + early bonus on pub_01 to pub_03, and about 500 on pub_04. Efficiency (about 100-120) and safety (125) come on top. Real play loses some of this to timing.

| Milestone | Public Final target | Purpose |
| :--- | :---: | :--- |
| V1 safe greedy | 550 | Submittable, zero crashes |
| V2 trip planner | 700 | Batching and looking ahead |
| V3 full | 770+ | Recon, endgame, relay, tuned draft |

These are [estimate] targets for deciding when to move on, not forecasts. We cannot see other teams' scores, so nobody can promise top 3.

---

## 3. Strategy

### Approaches considered

| | Idea | For | Against |
| :--- | :--- | :--- | :--- |
| A | Greedy rules with tuned weights | Fast, robust | Wastes capacity: poor batching, takes orders a better-placed drone should have |
| **B** | **Rolling trip planner**: build whole trips (charge, load a batch, deliver in order, land), assign them across the fleet, re-plan as things change | Handles batching, deadlines, charging and hazards in one score; uses the CPU we are given | More code; needs an exact flight model |
| C | Full simulation of many futures each tick | Strongest in theory | Too slow in pure Python at 125 ms per tick; future orders are unknown |
| D | Train a neural policy | None in 5 hours | Not enough time; hard to explain in the video |

**Recommended: B, built on top of A.** A is built first, is submittable within the first hour, and stays inside the final file as the emergency fallback.

### How the bot thinks

Every possible trip gets one score in real scenario points:

```text
trip score = points from its deliveries (value, on-time, freshness, early bonus)
           + small energy-efficiency effect
           - price of the drone's time (flying, loading, charging, waiting for a pad)
           - NFZ and risk penalties
```

The **price of time** is what makes a drone skip a far-away STANDARD order when a CRITICAL one is likely to appear soon.

1. **Draft.** Choose the fleet from map features (budget, pads, hub layout), using a table learned from simulated maps. The config does not reveal orders, so the mix must be robust. Current starting guess for a budget near 1000: 4 SCOUT, 2-3 RUNNER, 2-3 HEAVY.
2. **Look ahead.** Forecast wind, storms, NFZs and blackouts tick by tick from the published warnings.
3. **Plan trips** for the whole fleet, then improve them by repeatedly removing and re-inserting orders.
4. **Fly exactly.** Wind-corrected aim, detours around NFZs, and storms crossed only when that is cheaper than going round.
5. **Guard every action.** Nothing leaves the bot unless it is legal and leaves enough battery to reach a powered hub.
6. **Special situations.** Timed recon scans, blackout pre-charging, long-haul stops, one-way final trips.
7. **Fail safe.** Any internal error falls back to the simple safe policy for that tick instead of zeroing the map.

---

## 4. Simulated hidden maps: estimating the 60%

This is the core of the plan. We cannot see the 7 private maps, so we build our own.

### Building them

The generator uses distributions measured from the public maps, then pushes them in the directions the organisers named: *tighter budgets, heavier cargo, pad shortages, rotating blackouts, hub-and-spoke relays, larger recon zones, 145-205 orders*.

| Type | Stress | Main settings [estimate] |
| :--- | :--- | :--- |
| P1 archipelago | Named in the docs and viewer, in no public map | 4 hubs, strong wind, 2 storms, clustered orders |
| P2 tight budget | Few drones | Budget 800-900, 165-185 orders |
| P3 heavy cargo | HEAVY demand | About 45% of orders over 7.5 kg |
| P4 pad crunch | Charging queues | 1-2 pads per hub, 170-205 orders |
| P5 rotating blackouts | Hubs fail in turn | 2-3 blackouts, partly back to back |
| P6 hub-and-spoke relay | Long hauls | Hubs on one side, 600-900 unit deliveries, one blackout |
| P7 deep recon | Hidden value | 2-3 zones, 8-14 hidden orders each |

### Keeping ourselves honest

| Set | Maps | Used for |
| :--- | :---: | :--- |
| `clones` | 4 x 5 | Copies of the public maps' statistics, to test the generator itself |
| `dev` | 7 x 4 = 28 | Daily work and tuning |
| `val` | 7 x 4 = 28 | Accept or reject a change. Never tuned on |
| `vault` | 7 x 6 = 42 | **Opened once**, at the freeze |

**Is the generator realistic?** Run two different bots on the clones and on the real public maps. Each real score should fall inside the 10-90% range of its clones. If not, fix the generator before trusting any number from it.

**Estimating the Private Final.** Draw one map of each type at random, compute `0.70 * average + 0.30 * worst`, repeat 2,000 times, and report the low (10%), middle and high (90%) values.

**Accepting a change.** Same maps, old bot against new bot. Keep it only if:
- the mean gain on `val` is at least +3 points and is positive in at least 90% of resamples;
- the simulated Private Final does not drop;
- there are no new crashes, exceptions or timing problems.

**The limit of this method.** The settings above are our guess at the organisers' maps. The simulator is good for "is version B better than A?" and for finding weak map types. Its absolute number is only a rough guide.

---

## 5. Timeline

Assumes the 5 hours began at about 18:00 BD (the kit was published at 17:59) and end at **23:00 BD. Please confirm the real deadline**; if it differs, keep the "before end" column.

| BD time | Before end | Code | Video | Gate |
| :--- | :---: | :--- | :--- | :--- |
| 18:55-19:05 | 4:05 | Approve plan | Name the narrator | Plan approved |
| 19:05-19:35 | 3:55 | V1 safe bot, physics tests | | **G1**: 0 crashes, `--check` passes, submittable |
| 19:20-19:50 | 3:40 | Map generator, parallel runner | Save starter replays as "before" footage | **G2**: generator matches public maps |
| 19:50-20:45 | 3:10 | V2 trip planner | | **G3**: beats V1 on `val` |
| 20:45-21:20 | 2:15 | V3 recon, blackout, endgame, long haul | Draft script from real results | **G4**: each feature kept only if it wins |
| 21:20-21:50 | 1:40 | Draft table and tuning | Choose replay moments | **G5**: `val` gain confirmed |
| **21:50** | **1:10** | **Freeze behaviour.** Vault run, full checks | Final replays exported | **G6**: vault clean |
| 22:00-22:40 | 1:00 | Bug fixes only | Record and edit | 3-5 min video ready |
| 22:40-22:50 | 0:20 | Upload both files | Upload | Upload confirmed |
| 22:50-23:00 | 0:10 | Buffer | Buffer | |

If we fall behind, drop work in this order: relay by `UNLOAD`, idle repositioning, automatic tuning, storm crossing. **Never drop** the safety guard, the vault run or video time.

---

## 6. Video plan (300 points)

Human voice or written captions only. **AI voiceover is forbidden.**

| Time | Rubric | Content |
| :--- | :--- | :--- |
| 0:00-1:00 | Strategy and trade-offs, 35% | Points-per-order table, why trips beat greedy, fleet mix comparison, battery margin choice |
| 1:00-2:30 | Replay walkthrough, 30% | Starter vs final in Compare Mode; one batch trip, one NFZ detour, one timed recon scan, one blackout reaction |
| 2:30-3:30 | Generalisation, 20% | The 7 simulated map types, `dev`/`val`/`vault` split, weakest type and what we changed |
| 3:30-4:00 | Clarity and limits, 15% | How AI tools were used, what still goes wrong, what we would do next |

- The simulated hidden maps are our strongest story for the generalisation marks. Few teams are likely to show a held-out test.
- The code writes short `debug_label` tags (`batch3>H2`, `nfz_detour`, `rz1_scan`) so the replay explains itself.
- We will keep a log of what was tried and rejected, with numbers. That is direct evidence for "why this over alternatives".

---

## 7. Risks

| Risk | Protection |
| :--- | :--- |
| Exception on an unseen map | Per-tick fallback policy; 98 simulated maps; odd-input tests |
| CPU limit on a slower judging machine | Iteration caps; target at most 12 s of the 30 s locally and 400 ms for any tick |
| Results differ between runs | `--check` repeats inside one process, so it **cannot** catch Python's per-process string hashing. We also test in separate processes with different hash seeds |
| Tuning to our own simulator | `val` and `vault` split; public maps as a reality check |
| Generator is unrealistic | Clone test; prefer simple rules over finely tuned numbers |
| Running out of time | Working submission from G1 onward; ordered cut list |
| Editing organiser files by accident | Our maps live in `sim/maps/`. `run.py --all` runs every file in `scenarios/`, so nothing of ours goes there |
| Strategy leaks | The repo is private today (anonymous access returns 404). Keep it private |

---

## 8. Repo rules

- **Nothing is committed or pushed until you say so.**
- After that: one commit per passed gate, on `main` or a branch as you prefer, with `git pull --rebase` first because this is a shared repo.
- Before each push: `--check --all` passes and `git diff --stat origin/main -- skyfleet scenarios` is empty.

## 9. Needed from the team

| # | Question | Why it matters |
| :-: | :--- | :--- |
| 1 | Exact deadline and upload link | The timeline above assumes 23:00 BD |
| 2 | Team code | The file must be named `<team_code>.py` |
| 3 | Who narrates and edits the video? | They should start at about 20:45 |
| 4 | Video format and size limit | Avoids a last-minute re-export |
| 5 | Is a teammate also writing a bot? | Avoids conflicts in `bot.py`; two bots can be compared on the same simulated maps |
