# Decode the Storm | How each step works

This companion to [PLAN.md](PLAN.md) documents the original single-trip strategy. The [current joint planner](mayamoho/bot.py) uses `joint()`, `trip()` and `chain()` by default. See the [release guide](mayamoho/README.md) for current scores and tests.

**Quick commands**, run from the folder that contains `run.py` (on macOS or Linux use `python3` instead of `py`):

```powershell
py -B run.py --all                                  # official score on the 4 public maps
py -B -m unittest discover -s tests                 # 15 tests
py -B tools/gen_maps.py                             # once: create the synthetic maps in work/maps
py -B tools/sweep.py "LAM=0.12" "KH=0.7"            # compare settings on 60 maps, about 20 s each
```

**Files**

| Path | Purpose |
|---|---|
| [mayamoho/bot.py](mayamoho/bot.py) | Source for the default controller and both single-file submissions. |
| [tests/test_bot.py](tests/test_bot.py) | Physics against the engine, drafts, edge-case maps, determinism, sandbox. |
| [tools/gen_maps.py](tools/gen_maps.py) | Generates 56 tuning and 28 held-out maps. |
| [tools/bench.py](tools/bench.py) | Per-map score table for one bot. |
| [tools/sweep.py](tools/sweep.py) | Compares settings or bot files, with standard errors and a result cache. |
| [tools/diag.py](tools/diag.py) | Shows how drones spend their time and which orders are missed. |
| [tools/incidents.py](tools/incidents.py) | Prints the last ticks before every crash or NFZ hit. |
| [tools/profile_bot.py](tools/profile_bot.py) | CPU profile of one map. |
| `work/` | Generated maps, cached results, replays and old versions. Safe to regenerate. |
| `release/` | The named submission file. |

**Structure of `bot.py`:** `P` holds every tunable number. `Env` is the forecast and flight model. `SkyFleetController` drafts, searches trips, assigns them and emits actions. The main loop is `plan()`, and `decide()` only wraps it with a fallback.

<a id="step-01"></a>
## 01 Reproduce the starter

`work/starter.py` is the original bot. If it is missing: `git show b1cb0b7:bot.py > work/starter.py` (in Git Bash).

```powershell
py -B run.py --bot work/starter.py --all
```

Expected: 200.95, 176.90, 215.88, 100.22 and a final of 151.51. If these differ, the kit version changed, and nothing below can be compared until that is understood.

The starter loses 36 of 37 drones because it recharges at a fixed 40 battery, whatever the distance home, the cargo or the weather. `--check` still passes, so a passing check says nothing about quality.

<a id="step-02"></a>
## 02 Controller, tests and benchmark

- `run.py` builds the controller once to draft, then **builds a new one** for the game. Anything stored in `select_fleet` is lost.
- `decide` must return a plain `list`. A tuple, an exception or a time overrun scores 0 for that map.
- `decide()` therefore catches planning errors and uses `fallback()`: deliver if in range, charge at a hub, otherwise fly to the nearest hub. It has never triggered on our maps. The tests fail if it does, so it cannot hide a bug.
- CPU is limited by counting work, not by reading a clock, because clock-based decisions are not repeatable. After `WORK_CAP` flight evaluations the search narrows. Normal maps use 20,000–100,000 of the 400,000 allowed.

**To change it:** keep new numbers in `P`, so `sweep.py` can vary them without editing code.

<a id="step-03"></a>
## 03 Exact flight model

`Env` stores wind, storm positions and NFZ windows by absolute tick. It is reused until a new warning or an unexpected wind entry makes it wrong (`valid`).

- `step` is one engine move. It steers into crosswind, so the drone travels straight at the target.
- `sim` repeats it and returns ticks, position, `A`, `B` and NFZ hits.
- `leg` caches results and adds detours. When nothing is near, it uses a direct formula instead of simulating.

**The key trick:** cargo weight never changes speed, so a flight's battery cost is always `A + B × weight`. One simulation serves every possible load, and adding an order to a trip only adds `weight × B` to the earlier flights.

`DOCK = 24.95` and `DROP = 19.95` are deliberately below the engine's 25 and 20. Do not raise them, because observed positions are rounded.

**Check:** `test_predicted_flight_matches_engine` and `test_storm_forecast_matches_engine`. Straight flights in calm weather match the engine to within 0.05 battery.

<a id="step-04"></a>
## 04 Trips that always get home

In `search`, a trip counts only if its last flight reaches a hub with at least `RES + RESF × drain` battery left (5 plus 5% of the trip). This is decided before loading, so a drone never leaves with an order it cannot bring back from.

A loaded drone re-plans every tick over the cargo still on board. If a closure blocks its remaining deliveries, `rescue` can send it back with the package. At a dock it may recharge or unload the cargo. The order becomes available at that hub and retains its original freshness clock.

**To change it:** `RES=3 RESF=0.02` gained nothing and brought two crashes back on the maps tested. After touching this step, always look at the crash count first.

<a id="step-05"></a>
## 05 Storm and no-fly-zone routing

If a straight flight touches a hazard, `_leg` tries a waypoint on each side and keeps the cheapest path. Cost is ticks, plus battery divided by 9 (the time to recharge it), plus 25 per NFZ hit.

- Storm edges may be clipped if that is cheaper. Wider waypoints are tried only while the path still hits an NFZ.
- An NFZ in its warning phase counts for the ticks when it will be active, so drones avoid zones that are about to switch on.
- `command` remembers the waypoint in use (`self.way`), so drones do not switch sides halfway.
- A storm that has been announced to surge is assumed to stay large, because the end is not announced.

The route finder can still estimate the cost of a crossing. The dispatcher excludes known NFZ hits from normal trips, including empty approaches, scans, both sides of a recharge stop and return legs. It checks the delivery tick separately and rejects final hover positions covered by a future closure. A saved waypoint cannot override a cleaner route. If a drone needs rescuing, `home` ranks reachable hubs by predicted NFZ hits and then arrival time.

The old scoring penalty allowed a loaded drone to pick a negative-value route when every delivery option crossed a zone. In teammate case `clone/pub_02_4`, one Runner incurred nine hits from tick 75 to 83. Reproduce the control and the fix with `py -B tools/incidents.py work/v12.py mayamoho/maps/clone/pub_02_4.json` and repeat with `bot.py`. Run `py -B -m unittest discover -s tests -k Dispatch -v` for isolated regression cases without the teammate data.

**To investigate a hit:** `py -B tools/incidents.py bot.py work/maps/tune/syn_blackout_2.json`

<a id="step-06"></a>
## 06 Charging, blackouts and hub choice

- If a trip needs more battery than the drone has, `search` returns the number of charging ticks and `shift` reduces the value for the delay. The drone charges **before** loading, so perishables do not age on the pad.
- `cap` limits that charge: nothing during an outage, and only the remaining ticks during a warning.
- A drone with no trip charges until full, then waits.
- **Lopsided maps only:** `phi` compares each hub's share of demand with the drones heading there. If one hub has clearly less demand than the average (`GATE`), drones prefer to finish at under-served hubs, and idle ones move there (`rest`). Demand is learned from the orders seen so far.

**To change it:** test `PHI`, `GATE` and `REPO` on both `--only spoke` and all maps. Strong values help neither.

<a id="step-07"></a>
## 07 Trip value and assignment

`points` converts an order into real score points for a given delivery tick:

```text
value  = base_reward × priority weight × freshness
points = value × (700 + early bonus up to 60) / W    on time
       = value × 225 / W                             late but not expired
       + CU × (weight + 2) × distance                efficiency credit
trip   = sum(points) − time price × ticks − energy price × battery + hub positioning value
```

- `W` is the map's total reward, estimated from what has appeared so far.
- The time price `LAM` is 0.10 points per drone-tick, scaled up for smaller fleets, and falls to zero after tick 200.
- A Heavy gets half credit for orders a smaller drone could carry (`KH`), so it stays free for heavy cargo.

`assign` lets drones pick trips in turn, then tries 60 changed pick orders and keeps the best total. It uses a fixed seed. Two adjustments make the bids comparable.

- An empty airborne drone must usually return to a hub. `options` credits the time and energy cost of its cheapest reachable NFZ-free return against each pickup approach. If a pickup along that route costs 3.0 points of travel and the cheapest return costs 2.5, the extra cost is 0.5. A docked drone gets no credit.
- Loaded drones can bid for a future pickup at their projected landing hub. The bid loses `BUSY × ticks_until_landing` points, currently 0.05 per tick. This reduces the chance of leaving a package waiting while an available drone could deliver it.

**To change it:** `LAM` is the most sensitive setting. Try 0.085–0.12 first.

<a id="step-08"></a>
## 08 Fleet draft

`select_fleet` checks every affordable combination. It picks the one closest to 40% of the **budget** on Scouts, 35% on Runners and 25% on Heavies, with a strong penalty for unspent credits. Home hubs are dealt out in turn, Heavies first.

| Budget | Scout / Runner / Heavy |
|---:|---|
| 800 | 4 / 3 / 1 |
| 950 | 4 / 3 / 2 |
| 1000 | 5 / 4 / 1 |
| 1050 | 5 / 3 / 2 |
| 1100 | 5 / 5 / 1 |

**To change it:** `py -B tools/sweep.py "MIX=[0.35,0.45,0.2]"` (no spaces inside the brackets).

<a id="step-09"></a>
## 09 Multi-order trips and the last ticks

`search` builds trips one stop at a time, up to six stops, keeping the eight best partial trips at each length. All orders of a trip are loaded with one `LOAD`. Most trips still carry one order, because few compatible orders wait at a hub at the same moment.

In the last 45 ticks a trip may end in the air, provided the battery lasts until tick 239 at the worst-case hover cost.

<a id="step-10"></a>
## 10 Recon

A recon zone is a zero-weight stop worth 3 points per hidden order, reached as soon as the drone's sensor covers the zone centre. It joins trips like any other stop, so most scans happen on the way to a delivery. Every public zone and every held-out zone gets scanned.

<a id="step-11"></a>
## 11 Recharge stop while loaded

For drops more than 330 units away, `search` also tries one recharge stop at a hub on the way, unless an outage prevents charging. Replays show it as `via_<hub>`.

**Not built:** passing cargo between drones. It would help mainly on hub-and-spoke maps: a Heavy could carry several orders from a depot to the relay hub, and Scouts already waiting there could deliver them. This is the most promising idea left, and also the most complex.

<a id="step-12"></a>
## 12 Stress tests and selection

`gen_maps.py` copies the public maps' reward, deadline, weight and distance patterns and stretches them the way the guide describes the private maps:

| Type | What it stresses |
|---|---|
| `tight` | 800 budget |
| `heavy` | 45% Heavy-size orders |
| `pads` | One charging pad per hub |
| `blackout` | Four rotating outages |
| `spoke` | Two depots, a relay hub, far drops |
| `recon` | Three recon zones |
| `dense` | 205 orders, 950 budget |

**Procedure for any change**

```powershell
Copy-Item bot.py work/before.py
# edit bot.py, then:
py -B tools/sweep.py --bot work/before.py "bot=bot.py"
py -B -m unittest discover -s tests
```

Accept the change if the gain is clearly larger than its standard error, or is neutral and makes the bot safer or simpler, with no new crashes. If a result is weak or odd, use `tools/diag.py` and `tools/incidents.py` to find out why before trying another number.

Keep `py -B tools/bench.py --set hold` for final confirmation. Tuning on it would destroy its value. It has been used twice so far: 600.42, then 607.22 after the waypoint change, which had been chosen on the tuning maps alone.

**Teammate suite** — With the local `mayamoho/maps/` folders present and the existing `tools/bench.py` registration, run development before validation. The original bot for this comparison is in `work/v12.py`. The 42-map vault was opened once after freeze. Keep its result in [PLAN.md](PLAN.md) and use new maps for any future blind check.

```powershell
py -B tools/sweep.py --bot work/v12.py --set dev "bot=bot.py"
py -B tools/sweep.py --bot work/v12.py --set clone,val "bot=bot.py"
```

**Timing** on the public release self-check reached 0.032 s for initialization, 3.641 s of decision CPU per scenario and 0.063 s for the slowest tick. The limits are 5 s, 30 s and 2 s. Parallel benchmarks can produce higher readings.

<a id="step-13"></a>
## 13 Submission file

After editing `mayamoho/bot.py`, rebuild and verify the default bot and both copies named for the team.

```powershell
$code = (Get-Content team_code -Raw).Trim()
py -B mayamoho/tools/release.py
py -B mayamoho/tools/release.py --check
py -B run.py --bot "release/$code.py" --check --all
```

It must end with `All pre-submission checks PASSED`. Confirm the code against the official notice before uploading.

<a id="step-14"></a>
## 14 Video and submission

The video is 30% of the final score: 10 rubric points are worth 30 composite points, about the same as 50 points on every private map. It must be 3–5 minutes, in your own voice or with written captions. AI voiceovers are not allowed.

**Replays**

```powershell
py -B run.py --bot work/starter.py --scenario pub_04_frontier_relay --save-replay work/replays/pub_04_frontier_relay-starter.json
py -B run.py --scenario pub_04_frontier_relay --save-replay work/replays/pub_04_frontier_relay-final.json
```

Repeat with `pub_03_cold_chain_surge`. Open `viewer/index.html`, choose **… → Compare runs**, load the starter as A and the final as B, and press `V` for presentation mode.

| Time | Rubric | Show and say |
|---|---|---|
| 0:00–1:00 | Strategy, 35% | The starter lost 36 of 37 drones. Our rule: no trip without a way home. Explain points minus time price, and why refusing trips gains 15 points per map. Show the fleet table. |
| 1:00–2:30 | Replay, 30% | On Frontier, the starter loses six drones from ticks 46–62. In the updated replay, `D02_R` heads via H3 at tick 4, `D09_S` scans at 30 and `D06_R` loads four orders at 35. Final scores are 100.22 and 623.85. The new bot finishes with all drones alive. |
| 2:30–3:30 | Edge cases, 20% | Show Cold Chain's H1 blackout at ticks 90–135 and `D03_R` loading three orders at 133. The score improved from 215.88 to 688.60. Discuss the separate synthetic and teammate benchmarks. |
| 3:30–4:00 | Honesty, 15% | Hub-and-spoke maps are our weakest type, most heavy cargo is left behind, and cargo hand-offs are not built. Say that AI tools wrote the plan and code, and what the team decided and checked. |

These ticks belong to the current `bot.py`. If it changes, export the replays again and find new moments.

**Before uploading:** the video plays and the numbers are readable, the file is `<team_code>.py`, step 13 passes, and the portal, deadline and video format match the event notice. Upload only the controller and the video.
