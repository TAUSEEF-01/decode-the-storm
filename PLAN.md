# Decode the Storm | 14-step solution plan

**Start here.** This is the work queue for the five-hour final. [IMPLEMENTATION.md](IMPLEMENTATION.md) gives the algorithms, file edits, commands and tests for the same 14 numbers. The repository is still at the starter stage. Only the baseline investigation has been run.

**First decision for review** — Build a deterministic controller that checks the cost of getting home **before** accepting a delivery. Then allocate feasible trips across the fleet by expected score per busy tick. Keep a working single-order version while testing batches, scouting trips and transfers individually.

## What the starter actually does

Measured on kit `b1cb0b7`, engine `2.1.0`, Python `3.12.2`, with the original [bot.py](bot.py). Both `py -B run.py --bot bot.py --all` and `py -B run.py --bot bot.py --check --all` ran successfully.

| Public scenario | Score | Delivered | On time | Crashed / drafted | Crashes returning to charge |
|---|---:|---:|---:|---:|---:|
| Valley Ops | 200.95 | 28 / 145 | 22 | 9 / 9 | 8 |
| Gale Corridor | 176.90 | 26 / 155 | 20 | 8 / 9 | 5 |
| Cold Chain Surge | 215.88 | 38 / 160 | 26 | 9 / 9 | 7 |
| Frontier Relay | 100.22 | 15 / 145 | 10 | 10 / 10 | 7 |

**Public final 151.51** · mean 173.49 · minimum 100.22. All maps had zero invalid actions, zero no-fly zone (NFZ) violations and zero fleet safety points. Of 36 crashes, 27 happened during `rtb_charge` and 9 during `to_drop`. A passed self-check alone says little about survival. See the [Frontier failure trace](IMPLEMENTATION.md#step-04) for a reproducible example.

## What matters for winning

- The [guide](Decode_the_Storm_Final_Round_Guide.pdf) gives **60%** to seven private maps, **10%** to four public maps and **30%** to a 3–5 minute video. Each map set scores `0.70 × mean + 0.30 × minimum`. Prefer gains that hold on varied maps and protect the weakest result. A 10-point video improvement out of 100 adds 30 composite points.
- Delivery and on-time service account for 700 base points. Keep drones alive, then optimize **fresh, on-time weighted reward**. A late order earns only half delivery value and loses its on-time and early credit. Fleet safety is worth 125, energy efficiency 175, and early service up to 60 extra.
- The controller sees orders as they appear. Use geometry, costs, pads, warnings and current demand. Never dispatch by map name, known order schedule or hardcoded hub. The public results are a development baseline. Private performance is unknown.

## Work queue

The times below are proposed elapsed time budgets. Start with 01 and follow the numbered links. Record evidence below before marking a step complete. An optional experiment may finish with a documented decision to leave it disabled.

### 00:00–01:00 | Establish a testable model

- [ ] **01** [Preserve and reproduce the starter](IMPLEMENTATION.md#step-01) — Save a reference copy and replay. Verify the four scores and the self-check.
- [ ] **02** [Set up the single-file controller and tests](IMPLEMENTATION.md#step-02) — Preserve the API, centralize action validation and prove the refactor leaves scores unchanged.
- [ ] **03** [Model movement and action cost](IMPLEMENTATION.md#step-03) — Match engine transitions on wind, payload, hazards, range and battery boundaries.

### 01:00–02:00 | Keep drones in service

- [ ] **04** [Build the safe single-order loop](IMPLEMENTATION.md#step-04) — Validate pickup, delivery and escape together. Reproduce the unsafe starter decision and reject it.
- [ ] **05** [Plan around changing hazards](IMPLEMENTATION.md#step-05) — Compare direct, detour and wait options. Validate each next move against observed conditions.

### 02:00–03:10 | Improve the core controller

- [ ] **06** [Coordinate charging and hub choice](IMPLEMENTATION.md#step-06) — Account for queues, outages, escape hubs and partial recharges. Save the safe reference version.
- [ ] **07** [Rank trips and allocate orders across drones](IMPLEMENTATION.md#step-07) — Use freshness, deadlines, energy, trip duration and persistent reservations. Verify unique ownership.
- [ ] **08** [Tune the fleet and starting hubs](IMPLEMENTATION.md#step-08) — Compare affordable mixes under the same dispatcher. Save the strongest reliable single-order version.

### 03:10–03:55 | Test improvements independently

- [ ] **09** [Try two-order batches and last-tick deliveries](IMPLEMENTATION.md#step-09) — Compare both drop sequences with singles. Keep the final tick survivable.
- [ ] **10** [Use passive recon and test targeted scans](IMPLEMENTATION.md#step-10) — Measure newly delivered value against the cost of diverting a drone.
- [ ] **11** [Test a one-hub stop or relay](IMPLEMENTATION.md#step-11) — Verify draft order, payload, expiry and both drones' escape routes. Skip speculative transfers.

### 03:55–04:30 | Select and freeze

- [ ] **12** [Stress-test and select the release](IMPLEMENTATION.md#step-12) — Compare public and synthetic results separately. Inspect the worst map, safety, determinism and timing.
- [ ] **13** [Freeze the exact submission file](IMPLEMENTATION.md#step-13) — Run the checker on the named copy, save final replays and verify the file hash.

### 04:30–05:00 | Present and submit

- [ ] **14** [Record the video and verify submission](IMPLEMENTATION.md#step-14) — Show real decisions, evidence, trade-offs and limitations. Check both deliverables against the event notice.

**If time runs short**, keep the last passing single-order controller, defer optional features in 09–11, and preserve 12–14. Prepare the video outline and mark replay ticks during testing. Stop tuning by 04:30.

## Handoff and review

**Next action** — Run 01 in the repository root. Only `bot.py` will be submitted after renaming. Leave `skyfleet/`, `scenarios/`, the runner and viewer unchanged. Keep tests and replays local. The team code, portal, deadline and video file constraints must come from the event notice.

For each accepted or rejected change, append one row. Use the same step numbers in both files. Update the matching runbook section if a command, interface or policy changes. Keep the starter row as a fixed reference.

| Step / version | Change | Public scores in map order | Final / min | Crashes / NFZ / invalid | Evidence and next action |
|---|---|---|---|---|---|
| Starter `b1cb0b7` | Original greedy policy | 200.95 / 176.90 / 215.88 / 100.22 | 151.51 / 100.22 | 36 / 0 / 0 | Self-check passed. Save the reference replay in 01. |

**Questions for Claude or another reviewer**

1. Can a new warning invalidate a return route after pickup? Check the per-tick escape test, reserve and emergency behavior in 03–06.
2. Could a high-throughput policy starve heavy cargo or waste time switching hubs? Review the scoring approximation, reservation expiry and draft comparisons in 07–08.
3. Can any optional feature spend the same order, drone, battery or tick twice? Check the examples in 09–11 and the release tests in 12.
4. Can an improvement on one public map mask a worse minimum, timeout or weaker unseen-map behavior? Challenge the selection criteria before accepting a change.
