# Decode the Storm: implementation guide

Companion to [PLAN.md](PLAN_A.md). Status: **draft for approval, nothing built.**
Numbers marked *start* are first guesses to be tuned on `dev` maps.

---

## 1. Files

```text
bot.py                    our controller (copied to <team_code>.py for submission)
sim/gen.py                map generator
sim/suite.py              parallel runner and Private Final estimate
sim/compare.py            paired old-vs-new comparison
sim/tune.py               parameter and fleet search
sim/maps/{clones,dev,val,vault}/*.json
sim/out/                  results and replays (git-ignored)
tests/                    physics, safety, determinism, sandbox tests
EXPERIMENTS.md            every change tried, its numbers, kept or rejected
video/script.md           narration and shot list
```

`skyfleet/`, `scenarios/`, `run.py` and `viewer/` are never edited. Our maps must not go in `scenarios/`, because `run.py --all` runs every JSON there (`run.py:58`).

---

## 2. Inside `bot.py`

```text
select_fleet(config) -> Draft table
decide(state)
  try:
    World.update(state)     forecast wind, storms, NFZs, blackouts
    Planner.replan()        only when something changed
    Dispatcher.actions()    next step of each drone's trip
    Guard.check(actions)    legal and survivable, else a safe alternative
  except Exception:
    Fallback.actions(state) simple safe policy
```

`except Exception` is allowed; `BaseException` is blocked by the sandbox. Exceptions are counted, and the test suite fails if the count is not zero, so the fallback cannot hide bugs.

`select_fleet` runs on a separate instance from the one that plays, so it must not store anything on `self`.

### 2.1 World forecast

For each tick from now to now + 60, precompute:

| Item | Rule | Known for |
| :--- | :--- | :--- |
| Wind | Current value, then `wind_forecast` entries; after that hold the last known value | 20 ticks |
| Storm position | `pos(t+1) = pos(t) + v + 0.15 * wind(t+1)`, with the engine's wall bounce (`engine.py:464-504`) | As long as wind is known |
| Storm radius | Surge start is 10 ticks after `WARNING` first appears; ramps to `target_radius` over 5 ticks. The end tick is not published, so assume the surge continues until `CALM` | 10 ticks |
| NFZ | Exact `start_tick` and `end_tick` once visible | 15 ticks |
| Blackout | Same; also read `initial_hub_blackouts` | 15 ticks |

The wind used for a storm step is the **new** tick's wind, because the engine advances the tick and wind before moving storms.

### 2.2 Flight model

**Exact model** `fly_step(drone, target, t)` copies `engine.py:772-840`:

```text
speed = max_speed * (0.55 if start in storm) * (0.50 if start in active NFZ)
move  = min(dist, speed) toward target, then + 0.35 * wind, then clamp to the map
drain = (base + 0.035 * actual_dist + 0.12 * payload) * (2.4 if segment touches storm)
        + (6 if segment touches active NFZ)
crash if battery + 1e-6 < drain, or battery reaches 0 while airborne
```

**Wind-corrected aim**, with `w = 0.35 * wind` and `D` the vector to the goal:

- If `|D - w| <= speed`, target `position + D - w`. The drone lands exactly on the goal.
- Otherwise choose the unit direction `u` whose sideways part cancels the wind (`speed * u_side = -w_side`) and target `position + speed * u`.
- **Clamp the target to [0, 1000].** An out-of-range target is an invalid action, and orders lie as close as 45 units to the edge.

**Goal circles.** Aim for the nearest point inside 19.5 units (delivery) or 24.5 units (dock).

**Fast estimate** `leg(class, a, b, payload, t)` is used inside the search: ticks from speed plus the along-track wind, energy from the drain formula, plus a hazard surcharge. Cached by class, endpoints and a 4-tick time bucket. Every trip is re-checked with the exact model before its first action.

### 2.3 Routing around hazards

For each leg compare: straight line; left and right tangents around each blocking circle (radius + 8 *start*); waiting at the hub until the zone clears. At most two waypoints. Pick the lowest `time price * ticks + energy + 6.25 * NFZ ticks`.

- **NFZ:** avoided in practice, because one tick costs 6.25 points and halves speed. The test is for the *arrival* tick, so a zone that closes in time is ignored.
- **Storm:** crossed when the detour costs more. A crossing costs battery and speed but no direct penalty.
- **Order inside an active NFZ:** delay it, or drop it if it cannot be delivered in time.

### 2.4 Value of an order

```text
V     = base_reward * priority_weight / T
fresh = max(0.35, 1 - decay_rate * (t_deliver - t_first_load))    if perishable, else 1

t_deliver <= deadline:  V * fresh * (700 + 60 * slack)     slack only for URGENT and CRITICAL
t_deliver <= expire:    V * fresh * 225
later:                  0
```

- **`T`, the map's total value, is not visible to the bot.** Start from 47,700 (mean of the public maps) and blend in the value seen so far. It only affects the balance against safety, energy and time prices.
- Energy effect: about `-0.009` points per battery unit and `+0.00019` per unit of work, `(weight + 2) * distance(origin hub, target)`.

### 2.5 Trips

```text
Trip: drone, start hub, charge ticks, orders to load, delivery sequence,
      optional charging stop, landing hub, tick and battery at each point, score
```

Order of actions at the hub: **charge, then load, then leave.** Perishables start decaying at the load tick.

- Capacity: total weight within `max_payload`. *Start:* at most 3 orders for SCOUT, 4 for RUNNER, 6 for HEAVY.
- Sequence: all orders of up to 4 stops, insertion plus 2-opt above that.
- Landing hub: any powered hub, chosen by travel, pad queue and waiting orders, not simply the origin.
- Charge: only what this trip needs plus margin, or more if the pad is free and the drone would wait anyway.
- Battery margin: 3 units + 4% of trip energy *start*, larger when the trip extends past the 20-tick wind forecast.

Trip score = delivery points + energy effect - `time_price[class] * ticks` - NFZ cost.

*Start* time prices per tick: SCOUT 0.12, RUNNER 0.15, HEAVY 0.18. For scale, about 600 points over 9 drones x 240 ticks is 0.28 points per drone-tick on average.

### 2.6 Planner

Re-plan when an order appears, a drone docks, a hazard warning appears, or a trip slips by 2 or more ticks.

1. Flying drones keep their cargo; only the delivery sequence and landing hub may change.
2. Each drone may hold its current trip plus **one future trip**, so a fast drone does not grab an order that a returning RUNNER would batch better.
3. Insert orders by *regret*: first place the order that loses most if it does not get its best slot.
4. Improve for a fixed number of rounds (*start* 150): remove 3-6 orders (random, neighbouring or worst), re-insert, keep if better.
5. Start from the previous plan, so decisions do not flip back and forth.

**CPU control.** `time` cannot be imported, so rounds are capped by count. A running counter of leg evaluations switches to fewer rounds, then to greedy insertion only, if the map uses more than its share.

**Determinism.** `random.Random(fixed seed)`; every tie broken by id; never loop over a `set` of strings; never use `hash()` on a string.

### 2.7 Special situations

| Situation | Behaviour |
| :--- | :--- |
| Recon | Expected value = hidden count x average order value, credited to the hub nearest the zone. Scan when at least 2 drones (or 1 HEAVY) will be free there within about 6 ticks. Force a scan by about 60 ticks before expiry or tick 170. Prefer a SCOUT already passing within 160 units |
| Blackout warning | Charge drones there first; send others to powered hubs; treat landing there as "no charge until the end tick" |
| Pad queue | Predict pads by the engine rule (lowest battery percentage, then id); add waiting time to the trip |
| Long haul | Allow a charging stop at a middle hub with cargo aboard |
| Relay by `UNLOAD` | HEAVY carries bulk to a middle hub; faster drones finish. Built last, kept only if it wins on P6 maps |
| Idle drone | Charge; then move to the hub with the most unserved value if that beats waiting |
| Endgame (after about tick 200) | Few or no new orders: drop the time price toward 0, allow one-way trips if battery stays above hover cost until tick 239 |

### 2.8 Guard: the last check on every action

- One action per drone; no order loaded by two drones in one tick; weight fits; within 25 or 20 units, with 0.01 slack for rounded positions.
- Coordinates finite and inside [0, 1000].
- **Survival test:** after this step the drone can still reach a hub by exact simulation with margin, or it is a planned endgame trip.
- On failure: go to the best reachable hub; if none is reachable, choose the path with the lowest drain.

### 2.9 Draft

Offline, run the finished bot with many fleets on `dev` maps and store the best mix by budget band, pads per drone and hub spread. *Hub spread* is the mean distance from random map points to the nearest hub; one-sided layouts such as pub_04 score high and need range.

- Starting candidates from the capacity estimate: `S4 R2 H3`, `S4 R3 H2`, `S5 R3 H2`, `S6 R2 H2`, `S3 R5 H2`.
- Always at least one HEAVY: 8-24% of public value is over 7.5 kg.
- Order: HEAVY, RUNNER, SCOUT, so unloaders act before loaders.
- Home hubs: proportional to pads, at least one drone per hub.
- Verify the total cost and fall back to `None` (default fleet) if anything is inconsistent.
- No rules based on scenario names or ids.

---

## 3. Map generator (`sim/gen.py`)

Output uses the exact schema of the public files. Every map comes from a type and a seed.

### Measured from the public maps

| Quantity | Value used |
| :--- | :--- |
| Spawn ticks | Roughly uniform 0-205, about 0.7 per tick, with optional 20-tick bursts at 1.5-2x |
| Priority mix (S/U/C) | 45/36/19, 32/45/23, 32/31/37, 47/35/18 |
| Weight bands (up to 4 / 4-7.5 / over 7.5 kg) | 44/28/28, 46/29/26, 65/23/12, 38/37/25. Public maximum 11.5 kg |
| Reward, STANDARD | 98 + 0.045 x distance, sd 9 |
| Reward, URGENT | 112 + 0.065 x distance, sd 14 |
| Reward, CRITICAL | 150 + 0.07 x distance, sd 17 |
| Deadline window S / U / C | 32-50 / 25-38 / 21-30 ticks |
| Tight variant (pub_03) | 28-44 / 22-32 / 18-26 |
| Long-haul variant (pub_04) | Add about 0.022 x distance |
| Grace after deadline S / U / C | 22-36 / 20-32 / 18-28 |
| Distance from hub | 125-440; long haul up to 906 |
| Perishable | URGENT and CRITICAL only, 42-72% of them; decay 0.020-0.035 |
| Target position | 45-955 on both axes |
| Storm | Radius 74-82, speed 2.5-3.6; surge to 108-116 for 45-50 ticks |
| NFZ | Radius 72-88, 60-70 ticks, starting at tick 45-140 |
| Blackout | 40-45 ticks |
| Wind | 3-5 phases of 40-90 ticks, size 10-21 |
| Recon | Active at 25-30, expires at 180-190; hidden orders within about 70 units of the centre; deadline 24-38, expiry 50-69 after the scan |

### Changes per hidden type

| Type | Budget | Hubs (pads) | Orders | Special |
| :--- | :---: | :--- | :---: | :--- |
| P1 archipelago | 1000-1100 | 4 (3/2/2/2) | 155-175 | Wind 14-22, 2 storms, targets in 5-7 clusters |
| P2 tight budget | 800-900 | 3 (2/2/2) | 165-185 | 1 storm, 1 NFZ |
| P3 heavy cargo | 1000-1100 | 3 (3/2/2) | 145-165 | 45% over 7.5 kg, up to 15 kg |
| P4 pad crunch | 950-1050 | 4 (2/1/1/1) | 170-205 | Tight deadline variant |
| P5 rotating blackouts | 1000-1050 | 3-4 (2/2/2) | 155-180 | 2-3 blackouts, gaps from -10 to +20 ticks |
| P6 spoke relay | 1000-1100 | 3 (3/2/2), one side | 145-165 | Long-haul variant, 1 blackout, NFZ on the corridor |
| P7 deep recon | 1000-1050 | 3-4 (3/2/2) | 150-180 | 2-3 zones, 8-14 hidden each |

All types also get random storms, NFZs and perishables. Hub positions are random, at least 280 apart.

---

## 4. Test bench

**`sim/suite.py`** runs a bot over a folder with 6 worker processes, using the same sandbox and `_run_single_scenario` as `run.py`, and reports per map and per type: total, five components, crashes, NFZ ticks, invalid actions, exceptions caught, CPU total and slowest tick. It also reports the simulated Private Final at 10%, 50% and 90%.

**`sim/compare.py old.py new.py --set val`** reports the mean paired gain, the share of resamples with a gain, the change per type and the worst regressions.

**`sim/tune.py`** searches about 10 parameters: 3 time prices, battery margin, lateness buffer, planning rounds, batch limits, recon timing, repositioning weight, NFZ clearance. Random search on `dev`, best 3 checked on `val`. A `fast` setting with fewer rounds is used while searching; the winner is confirmed at full strength.

### Tests

| Test | Passes when |
| :--- | :--- |
| Physics | 2,000 random moves with storms, NFZs and wind match the engine to 0.001 in position and battery |
| Forecast | Storm positions 20 ticks ahead match the engine to 0.01 |
| Aim | Landing error under 0.01 when in range; never an out-of-range target |
| Safety | 0 crashes, 0 invalid actions and 0 caught exceptions across `dev` |
| Odd input | 1 hub, 1 pad, no orders, no storms, tiny budget, every hub in blackout: no exception |
| Fallback | A forced planner error still yields legal actions |
| Determinism | Same result in separate processes with different `PYTHONHASHSEED` |
| CPU | At most 12 s total, 400 ms per tick and 1 s init locally |
| Sandbox | `python run.py --bot <file> --check --all` passes |

---

## 5. Build steps

Each step ends with its tests passing, a line in `EXPERIMENTS.md`, and (once you allow it) one commit.

### G1: safe bot, about 30 min
1. Forecast and exact flight model, with physics, forecast and aim tests.
2. Order value, single-order trips, nearest powered hub landing, guard, fallback.
3. Simple draft from the starting candidates.
4. **Done when** `--check --all` passes, there are 0 crashes on the public maps, and the Public Final is near or above 550.

### G2: simulated maps, about 30 min, overlaps G1
1. Generator with clones and the 7 types; schema check by loading each map in the engine.
2. Parallel runner and comparison script.
3. **Done when** the public scores of the starter bot and of V1 fall inside the 10-90% range of their clones.
4. Write the `vault` maps and do not run them.

### G3: trip planner, about 55 min
1. Multi-order trips with sequence, landing hub and charge amount.
2. Regret insertion over the current and next trip.
3. Improvement rounds and CPU counter.
4. **Done when** it beats V1 on `val` under the acceptance rule and CPU is within target.

### G4: special situations, about 35 min
Add one at a time and measure each: endgame, blackout and pad prediction, recon timing, long-haul stop, repositioning, relay. **Keep only what wins.**

### G5: draft and tuning, about 30 min
1. Fleet search per map group.
2. Parameter search on `dev`, confirmation on `val`.
3. Extra work on the weakest type, since it drives the 30% worst-map term.

### G6: freeze, about 10 min
1. Copy to `<team_code>.py`, run every test and `--check --all`.
2. Run `vault` once and record the number. Afterwards, only fixes for crashes, exceptions or CPU.
3. Export replays for the video.

### Submission check
- [ ] File name, UTF-8, single file, no debug output
- [ ] `--check --all` passes on the exact file being uploaded
- [ ] SHA-256 of the uploaded file equals the tested file
- [ ] `git diff --stat origin/main -- skyfleet scenarios` is empty
- [ ] Video is 3-5 minutes, human voice or captions, plays from the uploaded link

---

## 6. Commands

```powershell
python run.py --all
```
```powershell
python run.py --bot bot.py --check --all
```
```powershell
python sim/gen.py --all
```
```powershell
python sim/suite.py --bot bot.py --set dev
```
```powershell
python sim/compare.py old_bot.py bot.py --set val
```
```powershell
python run.py --scenario pub_04_frontier_relay --save-replay sim/out/final_pub04.json
```

The `sim/` commands exist only after G2.
