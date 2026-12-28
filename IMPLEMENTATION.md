# Decode the Storm | Implementation runbook

Use [PLAN.md](PLAN.md) to track the 14 steps. This document describes **future changes** to the starter. The helper names, thresholds, time budgets and test files below are proposed design choices. Only the starter measurements are established results. Start the first implementation session at 01. On later sessions read the last handoff row and rerun its checkpoint before making changes.

**Design** — At each tick, simulate enough of a trip to answer three questions. Can the order be delivered while it is valuable? Can the drone survive the flight and reach a hub? Is this the best use of that drone and order given the other drones? Commit one action, observe what actually happened, then repeat. The engine supplies new orders and warnings throughout the run, so a fixed 240-tick itinerary would become stale.

## Repository map and sources

| Read or edit | Purpose |
|---|---|
| Edit [bot.py](bot.py) | The only runtime file. The starter has `__init__` at line 19, `select_fleet` at 22 and `decide` at 47. Keep those public signatures. Put every runtime helper here. |
| Create locally as needed | `tests/test_bot.py` for standard-library tests and `work/` for snapshots, replays and synthetic maps. Neither exists in the starter. Keep these out of the submission. |
| Read [README](README.md), [API](docs/API_REFERENCE.md), [rules](docs/RULES_AND_SCORING.md), [tooling](docs/DEBUGGING_AND_TOOLING.md) | The kit identifies the Markdown guides as authoritative. Check implementation details against the installed version. |
| Read [run.py](run.py), [validator](skyfleet/validator.py), [security](skyfleet/security.py) | Controller lifecycle, plain-list requirements, allowed imports, timing and determinism. |
| Read [engine](skyfleet/engine.py), [helpers](skyfleet/helpers.py), [scoring](skyfleet/scoring.py) | Observations, action order, physics and points. Only `skyfleet.helpers` may be imported by the controller from this package. |
| Read [scenarios](scenarios/) and [viewer](viewer/index.html) | Public inputs for offline analysis and playback. Leave the kit intact. Never read scenario files from the controller. |

[Guide pages](Decode_the_Storm_Final_Round_Guide.pdf) 1–2 cover the event and setup, 3–6 the draft, world and physics, 7–9 the API and sandbox, 10–12 scoring and maps, 13–15 replays, video and submission. The five-hour schedule is in [the checklist](PLAN.md).

<a id="step-01"></a>
## 01 Preserve and reproduce the starter

**Run from the directory containing `run.py`.** PowerShell commands below use the installed Python 3.12.2. The guide specifies Python 3.9+. No packages are needed for this design. On macOS or Linux substitute `python3` for `py` and use equivalent shell file commands. The `-B` flag avoids bytecode writes.

```powershell
Set-Location -LiteralPath 'D:\Downloads\DUCSE Documents\KU-decode\decode-the-storm'
py --version
git status --short
git diff HEAD -- bot.py
New-Item -ItemType Directory -Force -Path work | Out-Null
if (-not (Test-Path -LiteralPath 'work/starter.py')) {
    $starter = git show b1cb0b7:bot.py
    if ($LASTEXITCODE -ne 0 -or -not $starter) { throw 'Starter extraction failed. Check the repository revision.' }
    $starter | Set-Content -Encoding UTF8 -LiteralPath 'work/starter.py'
}
py -B run.py --bot work/starter.py --all
py -B run.py --bot work/starter.py --check --all
py -B run.py --bot work/starter.py --scenario pub_04_frontier_relay --save-replay work/frontier-starter.json
```

If the kit is an archive without Git history, copy the untouched starter to `work/starter.py` before editing. If a sandbox reports dubious ownership, verify the checkout path first. For this trusted checkout only, use the per-command form `git -c "safe.directory=D:/Downloads/DUCSE Documents/KU-decode/decode-the-storm" show b1cb0b7:bot.py` and apply the same prefix to status and diff. No global Git change is needed. Preserve existing user changes and prior snapshots. If work has begun, also run `py -B run.py --bot bot.py --all` on the current candidate. A different score warrants checking the file and kit version before comparing.

**Pass** when the starter reproduces 200.95, 176.90, 215.88 and 100.22, aggregate 151.51, all four deterministic checks pass and the replay opens. Timing varies. The local checker can pass with crashes or invalid actions. Check those counts separately.

**How to reproduce the diagnosis** — Export one replay per scenario using the example above. For each `CRASH` in `events`, find the frame at that tick and the drone with the event's `drone_id`. Count its `debug_label` once. Counting every `CRASHED` frame would count the same crash repeatedly. For pad delays, count every live drone-frame with status `NO_POWER` or `WAITING_PAD`. Replay frames show state after that tick's actions. For decision inputs, capture `get_observation()` before stepping the engine.

**Repeat after each meaningful edit**, once 02 has created tests. Run the single-map command first while debugging. Check the exit code of each command and investigate the first failure.

```powershell
py -B -m unittest discover -s tests -p "test_*.py" -v
py -B run.py --bot bot.py --scenario pub_04_frontier_relay --no-snapshots
py -B run.py --bot bot.py --all
py -B run.py --bot bot.py --check --all
```

Save a passing checkpoint with a fresh name, for example `Copy-Item -LiteralPath bot.py -Destination work/s06-safe.py`. Record the filename, feature switches and results in [PLAN.md](PLAN.md). To compare or recover an earlier policy, run it directly with `--bot work/s06-safe.py`. Save the current candidate separately before applying a rollback to `bot.py`.

<a id="step-02"></a>
## 02 Set up the controller and test boundary

**Edit `bot.py` in place.** Keep the starter policy for this refactor. Use `from __future__ import annotations`, `import math` and explicit imports from `skyfleet.helpers`. Use only other allowed modules if needed. Avoid I/O, `time`, OS access, dynamic attribute tricks, blocked names such as `open`, and global mutable state. No randomness is needed. Sort ties explicitly by IDs or fleet index. Do not rely on set iteration.

1. Put tuning values and optional feature switches together at the top. Separate action construction, physics, route evaluation, scoring and allocation into helpers below. Keep `decide` as the coordinator.
2. Make `select_fleet(config)` stateless. In `run.py::_run_single_scenario`, the runner constructs a controller on the default config **before** calling this method. A custom draft triggers another construction with the final fleet. Returning `None` reuses the first instance. Make `__init__` cheap and correct in either case. Store hubs, specs, limits and initial warnings. Initialize empty per-drone plans and claims on each instance.
3. Each tick build `hub_by_id`, `order_by_id`, `available_by_hub`, `drone_by_id` and `fleet_index` from the observation. Use the current order's `hub_id` for pickup. Save only IDs, intent and small numeric estimates across ticks. Reconcile against observed battery, cargo, location and status. Release vanished, expired or reassigned orders and crashed owners.
4. Centralize emission in `emit(action)`. Keep one entry per live drone keyed by ID, then return a **plain list of plain dicts** in fleet order. Include a fresh `debug_label` up to 32 characters on each action. A missing label can leave an old label in the replay. Never assume two actions per drone in one tick.

| Type | Required fields beyond `type` and `drone_id` | Last check before emission |
|---|---|---|
| `MOVE` | `x, y` | Finite non-boolean numbers in bounds, next step passes the safety check. |
| `LOAD` | `hub_id, order_ids` | Docked there, unique visible items available there, nonempty list, cumulative payload fits. See 11 for a paired transfer. |
| `UNLOAD` | `hub_id, order_ids` | Docked there and every listed ID in current cargo. |
| `DELIVER` | `order_id` | Carried, still visible and in range, with enough battery. |
| `CHARGE` | `hub_id` | Docked at that specific hub. |
| `IDLE` | None | Free at a hub. Airborne hover costs energy. |

The runner rejects a tuple or other non-list from `decide` as a fatal runtime error, even though the lower-level validator is more permissive and guide p. 8 groups this with invalid actions. Similarly, return a plain list for a custom draft. An invalid draft, controller exception or time violation can zero a scenario. An individual drone crash loses that drone and its cargo and reduces safety. Other deliveries still score.

**Tests** — Create `tests/test_bot.py` using `unittest`. In tests only, import `SkyFleetController` from `bot`, `SimulationEngine` from `skyfleet.engine` and validators from `skyfleet.validator`. Read a public JSON into a local dict or make a tiny fixture. Construct an engine for the default config, get and validate the draft, then create `SimulationEngine(case, record_replay=False, fleet_draft=draft)` and the controller for its config. On each tick call `get_observation()`, `decide(obs)`, assert plain list and unique IDs, then assert `engine.step(actions) == []` for valid bot runs. Inspect `engine.get_score()["stats"]` after the run. Keep deliberate engine boundary tests separate.

**Pass** when the starter scores are unchanged, two fresh runs agree, empty demand and missing drones cause no error, and no illegal import or invalid action appears. Later tests should assert invariants and new outcomes, without forcing the improved policy to match starter actions.

<a id="step-03"></a>
## 03 Model one tick, then a flight

**Add pure helpers to `bot.py`.** Read `engine.py:637–708` for observations, `772–839` for movement, `927–1005` for delivery and `1047–1103` for hover and crashes. Use the constants from `skyfleet.helpers` and class specs from config. The observed drone has no `base_drain` field.

**Define one clock convention.** A simulated state with tick `t` is ready to issue an action at `t`. Apply the action, record its event at `t`, then advance to `t + 1`. Loading at 10, moving at 11 and 12, then delivering at 13 earns credit at 13. Even a drop inside the pickup hub requires a separate delivery action.

Implement `predict_move(p, command, spec, payload, env)` returning the actual endpoint, drain and hit flags. Mirror the engine in this order.

```text
speed = max_speed × (0.55 if starting in storm else 1)
                  × (0.50 if starting in active NFZ else 1)
v = command - p
step = v × min(1, speed / length(v)) if length(v) > 1e-6 else (0, 0)
end = clamp_each_coordinate(p + step + 0.35 × wind, 0, map_size)
storm_hit = intersects_storm(p, end, current_storms)
nfz_hit   = intersects_nfz(p, end, active_zones)
drain = (base_drain + 0.035 × distance(p, end) + 0.12 × payload)
        × (2.4 if storm_hit else 1) + (6 if nfz_hit else 0)
```

Vector notation is shorthand. The library's geometry functions take separate coordinates. A move aimed at the current point still drifts and pays base drain. Tangency counts as intersection. A crossing can multiply drain even when the drone began outside the storm.

- `stationary_cost` returns zero for valid hub actions. Outside every hub, delivery uses 0.3 and hover uses 0.6, multiplied by 2.4 inside a storm, then add 6 inside an active NFZ. Neither drifts. Update payload **after** delivering. The engine rounds payload changes to four decimals.
- `aim` starts with the target center. To save energy, aim just inside the near edge of a docking or delivery circle and subtract the current wind drift from the desired endpoint. Clamp the **command**, simulate the result and re-aim each tick. If progress stalls, compare the center command. Use a small inward buffer, e.g. 0.05 units, for range checks because observed positions and battery are rounded to three decimals. Legal radii are inclusive, 25 for hubs and 20 for drops.
- `fly_leg(sim, target, radius, forecast)` loops until range is reached, advancing one tick per move. Return end state, first action, energy, ticks and hazard flags. Start with a static environment for unit tests, then use 05. Abort on negative energy, no progress for three moves or a fixed step cap. Start with 80 moves per leg. A capped or stalled leg is **unknown**, never free.
- The engine charges the full drain before accepting a landing. If `battery + 1e-6 < drain`, it crashes even inside a hub. Exact zero survives docked and crashes airborne. Enforce positive spare battery in the controller. `eta_ticks`, `estimate_battery` and `reachable_hubs` are coarse filters only. They cannot certify a wind-affected trip.

**Pass** by comparing one-step predictions against a fresh tiny engine fixture per case. Compare to unrounded engine fields within `1e-6` for exact initial inputs, or within 0.002 for rounded observations away from boundaries. Test crosswind, zero-distance commands, map clamping, storm crossing versus starting inside, stacked speed penalties, warning versus active NFZ and a docked delivery. A calm Scout moving 42 units with 2 kg uses `0.9 + 1.47 + 0.24 = 2.61`. Crossing a storm with that same actual distance uses 6.264. Also test insufficient, exact-zero docked and exact-zero airborne outcomes.

<a id="step-04"></a>
## 04 Replace the fixed battery threshold with a safe trip

**Replace the decision branches at starter `bot.py:53–112`.** The starter commits loaded drones to their first item and only checks a fixed 40-unit threshold when empty. That ignores the next payload, wind, return distance and charging location.

**Regression case** — In `work/frontier-starter.json`, follow `D02_S`. The original drone loads `O009` (3.7 kg) at tick 22 with 60.017 battery, delivers at 41 with 11.848 left and crashes at 46 on `rtb_charge`. The replay rounds battery to one decimal. Use the pre-action observation at tick 22 for the precise input. In a local test, replay the saved starter's decisions through tick 21 with the starter draft, then pass that observation to the new trip evaluator. It must reject **immediate direct departure** on this charge. It may charge first, use a safe stop or pick another order. Do not encode those IDs in `bot.py`.

1. Implement `evaluate_trip(drone, pickup, ordered_drops, now)`. Simulate empty travel to pickup if necessary, one `LOAD`, each loaded leg, one `DELIVER` per order, then travel to a reachable hub. Decrease weight after each drop. For a drone already carrying cargo, skip pickup. Return a plan with drone ID, pickup, ordered IDs, first action, load and delivery ticks, end hub, drain, reserve, next-free tick and failure reason. Reject stale IDs, infeasible cumulative weight and drops past `min(expire_tick, max_ticks - 1)`. A late but unexpired order remains an option.
2. Implement `best_escape(sim)`. Simulate a return to each candidate hub with the **current simulated payload**. Prefer a powered hub and treat any reachable dock as a refuge. Require every prefix to survive and positive reserve at the end. Start with `reserve = max(6, 0.08 × max_battery)`, plus 4 if travel extends beyond known wind or approaches a surge. Compare these values in 12. Require the full trip to fit before loading. Allow a docked charging plan if it would make the trip fit.
3. Start with unique local singles sorted by expected on-time weighted reward, then shorter travel and order ID. If no local work fits, consider a feasible empty reposition to a visible order. Recheck at arrival. With no useful trip, top up or idle at a hub. When airborne, use the safest return with a low energy cost. Save the chosen destination until it becomes unsafe or clearly inferior.
4. **Before each airborne action**, simulate its outcome and an immediate escape from that outcome with the remaining cargo. Re-evaluate the rest of the trip every tick and on new warnings. If the proposed action strands the drone, return now, even with cargo. At a hub recharge, unload for reassignment if infeasible, or resume. Clear failed intentions and prevent immediate reload of the same infeasible job.
5. If a new hazard removes every buffered route, first drop the discretionary reserve and try a physically survivable dock, including an unpowered one. If even that fails, compare a bounded set of one-step moves towards refuge or out of a hazard and a costed hover. Prefer survival, fewer violations, then lower remaining escape cost. Do not silently omit an airborne drone. No forecast can guarantee safety against all future events.

**Pass** when the regression above is caught, a short feasible trip is accepted, an expired order is removed from the plan and test drones survive a calm load–deliver–return cycle. Run all four maps. Record every remaining crash with its first unsafe tick, payload, forecast, planned escape and actual battery. Address hazard and power failures in 05–06 before tuning throughput.

<a id="step-05"></a>
## 05 Replan around wind, storms and no-fly zones

**Add `build_forecast(state)` and `route_leg(...)` around the simulator.** Read `engine.py:318–372` and `441–505`. Build the environment by absolute tick once per observation and share it across all candidate flights. Clear simulated paths each tick. Keep only the intended side of an obstacle or the next waypoint for continuity.

- Use observed conditions at `t`. For `t + 1`, apply any wind change first, then advance the storm center by `storm_velocity + 0.15 × new_wind`. Mirror a crossing at a map boundary and flip the outward intrinsic velocity component as in the engine. Carry the last known wind beyond the 20-tick forecast and mark that portion uncertain.
- The surge warning is 10 ticks and ramps last 5 ticks. Observations expose status, radius and target radius, with no exact future end time. Use the current radius for the current step and a conservative envelope up to `max(radius, target_radius)` for future warning/surge steps. Refresh each tick. Treat the storm as an energy and delay cost. A short, affordable crossing can beat a long detour.
- A visible NFZ has exact start and end ticks, inclusive. Project its status at **each simulated action**, including delivery and hover. Do not pass an unchanged `WARNING` to `intersects_nfz` for a future active tick. Reject normal routes touching an active zone. Leave a warning zone before activation or wait safely outside it. If already trapped, moving out can still count a hit because the segment starts inside.
- Try the direct path first. If blocked or storm-expensive, find the first obstructing circle at the predicted encounter. Try two sides using waypoints at `center ± normal_to_leg × (radius + clearance)`, starting with 12 units of clearance. Clamp, simulate both legs and reject intersections. If necessary, try a wider clearance and waiting at a hub until the restriction ends. Reject a drop inside an active zone unless an in-range point outside is safe or the zone clears in time.
- Compare viable paths by delivery credit, then time plus drain divided by charge rate. Prefer the previous side for near ties. Reset it when the obstacle clears or progress stops. Bound work to the direct option and at most four detours per blocked leg. Skip the candidate if none works. Use the same routing logic on the return trip.

**Pass** when a warning that activates mid-leg changes the route, tangency is rejected, the first tick after `end_tick` is clear and a moving storm can trigger a different safe path. Inspect Gale Corridor around wind changes at 50 and 100, and Frontier at 80 when the NFZ and surge begin. These are offline test times only.

<a id="step-06"></a>
## 06 Coordinate charging and select the next hub

**Add `charge_delay`, `choose_hub` and `charge_target`.** Read `engine.py:403–439` and `1019–1037`. The starter accumulated 95 `NO_POWER` drone-ticks on Cold Chain and 80 on Frontier. Waiting through an outage may be safe, but repeated charging requests there earn nothing.

1. Merge known `initial_hub_blackouts` and current `hub_blackouts` by ID. Respect each visible interval from `start_tick` through `end_tick`. At `WARNING` charging still works. At `OUTAGE` loading, unloading and resting still work. Charge can resume at `end_tick + 1` if no other outage overlaps.
2. For a candidate job compute the battery required **at pickup**, including escape and reserve. If it exceeds capacity, reject direct service. Otherwise estimate `ceil(max(0, required - predicted_battery) / charge_rate)` powered pad ticks. Account for the charging delay before testing deadlines and wind again. Charge before loading perishables. Do not keep charging to full if an attractive safe trip is ready.
3. For each hub, group likely charging requests by arrival tick. Available pads go to lowest `battery / max_battery` first, then drone ID. Simulate that queue over a short horizon, update batteries by at most 9 each tick and recompute after the real result. `occupied_pads` reports the previous tick. `WAITING_PAD` and `NO_POWER` imply zero gain. Never launch on predicted charge alone.
4. For each reachable hub compare travel ticks, predicted pad wait, blackout delay and recharge ticks. Break ties using valuable, unclaimed, payload-compatible demand and then hub ID. Prefer zero-drain waiting over a risky reposition. Preserve a second emergency hub if feasible. A fully charged idle drone with no visible demand should usually stay put.

**Pass** with a one-pad test where the lowest fraction wins, an equal-ratio ID tie, a blackout crossing the arrival tick and a docked drone able to load during a blackout. Inspect Cold Chain's outage at 90–135 and Frontier's at 110–150. Aim for zero crashes, invalid actions and avoidable NFZ hits across all four maps with useful deliveries on each. If a drone still crashes, reproduce the earliest bad choice before increasing search or adding features. Save `work/s06-safe.py` when stable.

<a id="step-07"></a>
## 07 Score trips and assign the whole fleet

**Implement `order_credit`, `candidate_trips`, `assign` and `reconcile`.** Replace the starter's priority rank and tick-local `claimed` set. A nearby urgent order can be more valuable than a distant critical order that will arrive late.

### Price one delivery

Use [the scorer](skyfleet/scoring.py) as the offline reference. At projected delivery tick `d`, use the observed `first_loaded_tick` if it is `not None`, including tick 0. Otherwise use the planned first pickup tick. Let `W` denote total base reward times priority across all orders, including hidden orders. It is unknown online.

```text
weight   = 1 for STANDARD, 2 for URGENT, 4 for CRITICAL
fresh    = 1 for ordinary cargo
         = max(0.35, 1 - decay_rate × max(0, d - first_pickup)) otherwise
value    = base_reward × weight × fresh
slack    = clamp((deadline_tick - d) / max(1, deadline_tick - spawn_tick), 0, 1)
early    = 60 × slack for on-time URGENT or CRITICAL, 0 otherwise
credit   = value × (450 + 250 + early)      if d <= deadline_tick
         = value × 225                      if deadline_tick < d <= expire_tick
         = infeasible                       if d > expire_tick or d >= max_ticks
```

Apply the infeasibility test **first**. The delivery, SLA and bonus contribution in points is approximately `credit / W` before component rounding. Use the numerator for comparing options in one map. For a base-100 urgent perishable spawned at 0, loaded at 5, decay 0.03, deadline 25, delivery at 15 gives freshness 0.70, value 140, slack 0.40 and credit 101,360. Delivery at 26, if unexpired, gives freshness 0.37, value 74 and credit 16,650. This gap motivates prioritizing feasible on-time deliveries.

### Price a complete trip

- Start with `rate = sum(credit) / max(1, busy_ticks)`. Count approach, queue and precharge, load, moves, service actions, escape and estimated time to replenish the energy used. Count any given charging tick only once. Use a consistent end condition such as ready for another comparable trip. Close to the horizon cap the opportunity cost as in 09.
- Safety is a feasibility check. With deliveries, safety is `125 × clamp(1 - 0.20 × crashes - 0.05 × NFZ_hits - 0.004 × invalid, 0, 1)`. Before saturation, a crash costs 25 points plus future capacity, a hit 6.25 and an invalid action 0.5.
- For close rates, compare `sum((kg + 2) × distance(origin_hub, drop)) / max(1, trip_drain)`, then on-time slack, lower empty travel and stable IDs. This estimates useful work per battery. The real energy term is fleet-wide, `175 × eff / (eff + 32) × min(1, delivered / max(1, 0.30 × total_orders))`, where `eff = useful_work / total_battery_used` for positive drain. Energy and safety are zero with no deliveries. The rate is a heuristic. Use actual final scores to choose policies.
- Record full coverage thresholds of 44, 47, 48 and 44 deliveries for the four public maps during review. These are offline diagnostics only. The online controller cannot see the final order count.

### Allocate without conflicts

1. Resolve emergencies, carried orders and committed transfers first. Rebuild available tasks from the current observation. Maintain `claims[order_id] = (drone_id, pickup_hub, eta, last_progress_tick)`. The engine has no reservation action.
2. For every free drone filter by remaining payload, visibility and remaining time. Compute a cheap rate estimate using straight-line time and predicted value. Keep, initially, six candidates per drone, including the best local job, a promising remote job and one job that requires this class when available. Simulate the best few in full. Expand within the cap if earlier candidates fail.
3. Build a global list of feasible bids. Sort by decreasing rate, then credit, efficiency, earlier deadline, fleet index and ordered IDs. Accept only if the drone and all requested order IDs are still free. Record the claims immediately. Give losing drones their next feasible choice. Recheck charging assumptions after assigning the queue.
4. Keep an approaching owner if still viable. Release on disappearance, pickup by another drone, change of hub, infeasibility, missed pickup ETA plus two ticks, or three ticks without progress. Count planned charging or deliberate hazard waits as progress only until their predicted end. Start with a 15% gain threshold for switching an unladen drone's viable target. Release the old claim atomically. Never reassign carried cargo by merely changing a dict.
5. Emit one action from each selected plan. For unassigned drones consider safe charging, opportunistic recon or return. Ignore unconfirmed future pickups when counting cargo.

**Final tick loop in `decide`** after all features are integrated.

```text
index observation and reconcile claims, cargo and prior intentions
build one forecast and estimate pad queues
protect emergency routes and continue viable loaded trips
consider any paired handoffs before spending either drone's action
rank singles and enabled batch or recon proposals for remaining drones
allocate conflict-free plans, fill gaps with charge, return or docked idle
validate actions against the observation and projected fleet execution order
return one plain list, then use the next observation to confirm results
```

**Pass** with the numeric example above, deadline and expiry equality, first pickup at tick zero, a fresh versus decaying tie, two drones pursuing one order, a claim that becomes unreachable and an order disappearing from cargo. Compare with 06 on all four maps. Inspect score components, late deliveries, idle time and empty travel if throughput falls.

<a id="step-08"></a>
## 08 Select the fleet and distribute starting positions

**Replace `select_fleet` only after the single-order dispatcher works.** Drafting sees no order list. Use the supplied costs, size, hubs, pads, initial weather, announced outages and recon windows. Keep the starter draft as an offline comparison.

| Class | Cost | Speed | Payload | Battery | Base drain | Sensor |
|---|---:|---:|---:|---:|---:|---:|
| Scout | 80 | 42 | 4 kg | 85 | 0.9 | 160 |
| Runner | 110 | 32 | 7.5 kg | 115 | 1.1 | 100 |
| Heavy | 150 | 22 | 16 kg | 155 | 1.5 | 80 |

**Why keep a mix?** Offline counts include hidden orders. Across the four JSON files, the numbers requiring a Heavy are 40, 38, 19 and 34. Cold Chain has 104 of 160 orders light enough for a Scout. Frontier's median straight-line distance from origin to drop is about 581 units, versus 221–265 elsewhere. The starter cycles classes and hubs with the same index, placing all three Frontier Heavies at a single hub even though 30 of its 34 Heavy-only orders originate at the other two. Separate class selection from placement.

1. Enumerate integer triples `(scouts, runners, heavies)` with size 1 through `max_fleet_size` and cost within `fleet_budget`. Try a balanced target share `(0.45, 0.33, 0.22)`. If affordable, include at least one of each. Relax the mix for small budgets. Rank by lowest `sum(abs(actual_share - target_share)) + unused_credits / budget`, then higher spend, more drones and a stable tuple. Fall back to `None` if no valid combination exists.
2. Spread each class before duplicating it. Assign Heavies first to distinct hubs supporting broad access to other hubs, then Runners and Scouts. One deterministic key to minimize is `(same_class_count, assigned_count / max(1, pads), predicted_outage_at_first_return, mean_distance_to_other_hubs, hub_id)`. For Scouts prefer proximity to an early recon zone on geographic ties. Define missing distances as zero for a single hub. Treat location as a starting point, allow later repositioning.
3. Emit ordinary dicts with `drone_class` and `home_hub`. Order likely senders before receivers if enabling same-tick relays. Execution follows the fleet list. Verify size, cost and hub IDs locally before returning.
4. Compare the starter, balanced, Scout-heavy `(0.55, 0.30, 0.15)` and Runner-heavy `(0.30, 0.50, 0.20)` mixes using the same routing code. Test a second Heavy when long-distance demand suffers. Compare placement separately. Retain a general rule with evidence across maps. Avoid learning a map identifier from its budget or geometry.

**Pass** on a one-hub case, budget 80, a fleet size cap of 1, exact-cost boundaries and all public configs. Require deterministic valid drafts and no new safety regressions. Record the chosen fleet, rejected alternatives and results. Save `work/s08-single.py` as the fallback for experiments.

<a id="step-09"></a>
## 09 Test paired deliveries and the end of the run

Treat 09–11 as separate switches, initially off. Compare each change against 08 and then against the best accepted combination. If time is limited, prioritize the end-of-run check and leave speculative features off.

**Pairs** — In `candidate_trips`, take at most four promising orders at the same pickup hub. Filter pairs by total payload. Favor nearby drops or a second drop along the first route. For at most three pairs per drone try both delivery sequences. Pay one load tick, two separate delivery ticks and actual payload-dependent drain on each leg. Recompute both freshness values, deadlines and the empty return. Reject if either expires or the trip fails the reserve check. Compare against the best single and the alternative of giving the second item to another free drone. Accept the pair only when the fleet benefits. Reserve both IDs together. After pickup track drop order explicitly, independent of cargo list order.

**End of run** — Always reject jobs with delivery beyond `last = max_ticks - 1`. In the last few ticks compare total achievable credit before `last`. Ignore recharge costs beyond it. A terminal flight may waive return **only** if the simulation shows a positive battery through the last action, including all remaining airborne hover costs and hazards. Keep normal escape checks for earlier trips. A docked drone with no further work should idle. A delivered item on tick 239 counts. A load at 239 cannot become a new delivery.

**Pass** when a pair that barely fits is legal, overweight pairs are excluded, the preferred sequence can reverse, one expired item does not strand the other and a final delivery cannot exhaust the drone. Keep batching only if it improves the comparison in 12.

<a id="step-10"></a>
## 10 Unlock recon orders when useful

**Start with passive scans.** The starter already scanned every public zone with recon, at ticks 25, 151 and 40 on maps 2–4. The useful metric is what gets delivered after discovery. Review `engine.py:533–564` and `1180–1205`.

1. Track future windows from `initial_recon_zones` and active unscanned zones from the observation. A scan succeeds during `active_tick <= t <= expire_tick` if the movement segment, including a stationary point, comes within the drone's **sensor radius of the center**. The displayed zone radius is cosmetic.
2. Prefer a passing trip for a close tie. If no assigned route will scan soon, test sending one otherwise idle, safe drone toward the nearest point inside sensor range. Rank zones by hidden count per extra tick, with a useful delivery window left. Reserve one scanner per zone, cancel when scanned, and avoid diverting loaded perishables. Budget the return.
3. Orders are revealed during execution with deadlines relative to scan time. The entire action list has already been validated. Wait for the next observation to assign them at the reported hub. Unscanned hidden orders still count in the final denominator. There is no direct scan bonus.

**Pass** with a stationary scan, a segment whose endpoints are outside sensor range, a pre-activation miss and a large displayed zone with a center out of range. Compare delivered reward from newly visible IDs and lost ordinary deliveries with dedicated scans off and on.

<a id="step-11"></a>
## 11 Compare an intermediate charge with a relay

**Use this selectively on long trips.** A handoff consumes capacity on two drones. A Heavy-only item still requires a Heavy after transfer. First compare direct service and one intermediate hub where the same carrier can recharge while loaded. Charge time continues to age perishables.

- Consider a transfer only for a valuable trip that is infeasible or materially delayed otherwise. Shortlist one intermediate hub near the route and a compatible free receiver that can reach it in time. Simulate both approaches, waiting, remaining delivery and both escape routes. Count both drones' occupied ticks and lost alternatives. Prefer the simpler feasible trip on ties.
- Store one transfer record with order, hub, sender, receiver, rendezvous tick and timeout. Lock both participants for the planned handoff. At the hub confirm actual positions within 25, visible cargo, receiver payload, battery and delivery viability. `UNLOAD` and `LOAD` work without power.
- If the sender acts earlier in **fleet order**, it may unload and the later receiver may load that same visible ID on the same tick. This still consumes each drone's action for that tick. Validate the pair together by projecting the sender's change to order availability. Reordering the returned list cannot change execution order.
- For a reversed order, unload first and wait for a later observation showing `AVAILABLE` at the transfer hub before loading. Cancel the pair if delayed, expired or unsafe. Reassign a stranded available order through the normal dispatcher. Keep `origin_hub_id` and `first_loaded_tick` unchanged. Limit each order to one planned transfer to prevent loops.

**Pass** with a controlled two-drone fixture for each fleet order, an absent receiver, an overweight receiver and a blackout. Require zero invalid actions, unchanged freshness clock, one owner and one delivery. If a relay does not improve total results, keep the single-carrier strategy and explain the trade-off in the video.

<a id="step-12"></a>
## 12 Test generalization, timing and regressions

**Run the 01 test loop** on every candidate. Compare with the last accepted version, changing one feature or threshold at a time. Keep all four scores in public order. Check these specific failure modes using the public JSON files as read-only fixtures.

| Public scenario | Budget / pads | Orders / perishable / hidden | What to inspect |
|---|---|---|---|
| `pub_01_valley_ops` | 1000 / 3+3+3 | 145 / 36 / 0 | Simple service rate, empty repositioning, storm detour and NFZ at 75–145. |
| `pub_02_gale_corridor` | 1050 / 3+3+2+2 | 155 / 58 / 6 | Two storms, changing crosswind, two NFZ windows and useful scans. |
| `pub_03_cold_chain_surge` | 1000 / 2+2+1 | 160 / 79 / 6 | First pickup age, pad waiting, blackout, avoidable late service. Its storm has no surge in this kit. |
| `pub_04_frontier_relay` | 1100 / 3+2+2 | 145 / 31 / 8 | Empty opening tick, long returns, heavy coverage, delayed power and the 04 regression. |

### Stress cases outside the official suite

Use Python's standard library in tests or a local script under `work/`. Load a public map, deep-copy it, set a distinct `id`, change one feature and write a UTF-8 JSON under `work/cases/`. Never save these in `scenarios/`. Run this example from the repository root with a fresh case name.

```powershell
@'
import json
from pathlib import Path
src = Path("scenarios/pub_03_cold_chain_surge.json")
case = json.loads(src.read_text(encoding="utf-8-sig"))
case["id"] = "stress_one_pad"
for hub in case["hubs"]:
    hub["charge_pads"] = 1
out = Path("work/cases/stress_one_pad.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(case), encoding="utf-8")
'@ | py -B -
py -B run.py --bot bot.py --scenario work/cases/stress_one_pad.json --check
```

The untouched starter scored 230.30 with 41 deliveries and eight crashes in this one-pad case. The self-check passed. Compare candidates against the same fixture. A higher score here than on the original Cold Chain map illustrates how a change in queue timing can alter the entire sequence of decisions.

Add a smaller budget with a matching valid default fleet, a heavier cargo mix, a second outage at a different hub, reversed crosswinds, empty orders and a dense 205-order case. For the dense case duplicate ordinary orders with unique IDs and vary their spawn times while preserving deadline and expiry offsets. Count hidden orders toward 205. Mirror a map by replacing every x coordinate by `map_size - x` and reversing all x velocities, including wind. Rename all hub IDs consistently in hubs, fleets, orders and outages to detect hardcoding. Keep at least one combined case unseen during tuning. Changing just the seed does not regenerate these fixed maps.

```powershell
Get-ChildItem -LiteralPath work/cases -Filter '*.json' | Sort-Object Name | ForEach-Object {
    py -B run.py --bot bot.py --scenario $_.FullName --check
    if ($LASTEXITCODE -ne 0) { throw "Failed case $($_.Name)" }
}
```

### Decision rule for accepting a change

1. **Validity first.** Require the checker to pass, zero invalid actions and no avoidable crashes. Inspect NFZ hits, expired cargo and every new safety regression. Test a fresh process as well as repeated runs. `--check` compares score, frames and events. The empty-order fixture should survive and score zero.
2. **Keep timing headroom.** Official limits per scenario are 5,000 ms CPU for module load, draft and initialization combined, 30,000 ms CPU for all decisions and 2,000 ms wall time for any tick. 125 ms is the average CPU budget over 240 ticks. Proposed local targets are below 1,000 / 12,000 / 500 ms respectively. Read `init_cpu`, `total_cpu` and `max_wall` in `--check`. Windows CPU readings can be quantized. Profile externally if needed. Never use a clock to break decision ties.
3. **Bound computation.** Reserve work for all live drones' escape and continuation checks first. Start with six shortlisted singles per free drone, three pairs and one relay candidate per relevant job. Cap optional full-trip evaluations fleet-wide, initially 80 per tick. Visit drones in deterministic rounds so later drones get a first choice. Reuse forecasts, distance tables and identical per-tick leg results keyed by start point, class, payload, tick and destination. Include battery in the key if feasibility is cached. If slow, cut relay search, pairs and shortlist sizes in that order, keeping safety checks intact.
4. **Select on results.** For public maps compute `0.70 × mean + 0.30 × minimum` using all four final scores. Compute the same statistic separately on a fixed, meaningful stress set, excluding deliberate zero-demand fixtures. Compare old and new on exactly the same cases. Prefer a higher public aggregate with no material loss in the public minimum or stress minimum. Investigate any loss and log the trade-off. A faster, simpler policy wins a near tie. Retain a passing checkpoint if results are inconclusive.
5. **Log evidence.** In the checklist row include the snapshot path, four scores, aggregate, minimum and incident counts. Link or record stress results, worst timing, feature flags, and one replay tick showing the effect. Use single-map `--no-snapshots` for on-time, late, efficiency and coverage details. Check the final score rather than an intermediate frame whose denominator can change. Synthetic scores do not predict an official private score.

**Pass** when the named checkpoint can be rerun from a fresh process with the recorded results, passes all required checks and improves on the starter without sacrificing the weakest case. Report any remaining exception honestly. If the time box ends, choose the best verified controller available.

<a id="step-13"></a>
## 13 Freeze and verify the file that will be submitted

Read the assigned team code from the official notice. Keep the development file and put the named copy in a dedicated local folder. Run the following from the repo root after the last accepted edit.

```powershell
$teamCode = Read-Host 'Assigned team code without .py'
if ([string]::IsNullOrWhiteSpace($teamCode) -or $teamCode.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -ge 0) { throw 'Check the team code' }
New-Item -ItemType Directory -Force -Path work/release | Out-Null
$submission = Join-Path 'work/release' "$teamCode.py"
if (Test-Path -LiteralPath $submission) { throw 'Preserve the earlier release before creating another' }
Copy-Item -LiteralPath bot.py -Destination $submission
if ((Get-FileHash bot.py).Hash -ne (Get-FileHash -LiteralPath $submission).Hash) { throw 'Copy mismatch' }
py -B run.py --bot $submission --check --all
if ($LASTEXITCODE -ne 0) { throw 'Release self-check failed' }
py -B run.py --bot $submission --all
if ($LASTEXITCODE -ne 0) { throw 'Release scoring failed' }
Get-FileHash -LiteralPath $submission
git diff HEAD -- skyfleet scenarios run.py viewer
```

Verify that the controller is UTF-8, contains `SkyFleetController`, has no dependency on tests or local files and reproduces the accepted scores. Check the working tree for unexpected changes without discarding user work. Record the hash. If anything changes after freeze, repeat the checks and regenerate affected replays.

```powershell
py -B run.py --bot $submission --scenario pub_04_frontier_relay --save-replay work/frontier-final.json
py -B run.py --bot $submission --scenario pub_03_cold_chain_surge --save-replay work/cold-final.json
py -B run.py --bot $submission --scenario pub_04_frontier_relay --view
```

Use one explicit scenario per replay. `--all --save-replay` saves only the first map, and `--check` returns before replay export. `--view` writes `viewer/replay.json` and starts a local server. Stop it with Ctrl+C when finished. Alternatively open `viewer/index.html` and load saved JSON files.

**Pass** when the exact team-named file passes the sandbox, timing, draft and determinism checks, both replays correspond to the frozen bot and the team has verified the event's submission requirements.

<a id="step-14"></a>
## 14 Present real evidence and verify both deliverables

Open the viewer's **… → Compare runs**. Load the Frontier starter into A and the frozen Frontier run into B. Use Space to pause, arrows to step, Home to reset, F to follow, L for labels and V for presentation mode. Find the actual delivery and crash events in the log. A changed draft can give the same ID a different role, so compare the decision and outcome. Use the actual final run for all claims. Avoid the viewer's sample replay.

| Time in a four-minute video | Rubric | Evidence to show |
|---|---|---|
| 0:00–1:00 | Strategy and trade-offs, 35% | Explain the 27 return crashes, the chosen fleet, how a trip earns credit and the reserve test. Show a tested alternative. |
| 1:00–2:30 | Replay walkthrough, 30% | Compare the starter's ticks 22–46 with one real improved decision. Pause on a route, charge or detour. Show the actual score and safety changes. |
| 2:30–3:30 | Generalization and edge cases, 20% | Show a second map with an outage or decaying cargo. Explain an unseen-layout stress test and how recon or relays were evaluated. |
| 3:30–4:00 | Clarity and limitations, 15% | State a remaining weakness, which features were dropped and how AI tools were used. Distinguish local tests from unknown private results. |

**Final check** — The video must last 3–5 minutes. Use the team's own voice or legible written captions. AI-generated voiceovers are prohibited. Verify playback, captions and readable metrics. Check the official portal, deadline, exact team prefix, video format and size from the event notice. The two deliverables are one UTF-8 `<team_code>.py` and the explanatory video. The team should confirm that both are accepted by the portal and retain the receipt. Do not include the plans, test code, scenarios or runner.

**Scoring reminder** — For a video mark `v` out of 100, the composite is `0.60 × private_final + 0.10 × public_final + 3 × v`. No hard 1,000-point cap applies. The guide lists eligibility, composite, private result, worst private map, fewer crashes, fewer NFZ hits, fewer invalid actions, lower CPU and team code as tie-break considerations. Keep the final handoff row accurate even if a feature was never enabled.
