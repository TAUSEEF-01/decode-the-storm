# Decode the Storm repository instructions

## Where commands run

- Work from `decode-the-storm/`, the directory containing `run.py`, `bot.py`, and `tests/`.
- On Windows use `py -B`; on macOS/Linux use `python3 -B`.
- The project has no package manifest, build step, or configured linter. Python 3.9+ is required.

## Build, run, test, and submission commands

```powershell
# Run one public scenario
py -B run.py --scenario pub_01_valley_ops

# Run one scenario and launch the replay viewer
py -B run.py --scenario pub_01_valley_ops --view

# Run all four public scenarios
py -B run.py --all

# Run with a different controller
py -B run.py --bot work/v12.py --all

# Run the joint planner suite, rebuild, then test the generated default bot
py -B -m unittest discover -s mayamoho/tests -v
py -B mayamoho/tools/release.py
py -B -m unittest discover -s tests -v

# Run one test by name
py -B -m unittest discover -s tests -p test_bot.py -k test_loaded_drone_turns_back_from_closed_drop -v

# Run an entire test class
py -B -m unittest discover -s tests -k Dispatch -v

# Run pre-submission security, timing, draft, and determinism checks
py -B run.py --check --all

# Save a replay for viewer comparison
py -B run.py --scenario pub_01_valley_ops --save-replay work/replays/pub_01.json
```

For tuning, use `tools/sweep.py`, and inspect failures with `tools/diag.py` or `tools/incidents.py`. The repository's established workflow distinguishes tuning and held-out sets: do not tune against `hold` or open the vault repeatedly. Read `IMPLEMENTATION.md` before changing strategy or command-line tuning procedures.

After a controller change, run `py -B mayamoho/tools/release.py`, verify with `py -B mayamoho/tools/release.py --check`, then run `py -B run.py --bot "release/<team_code>.py" --check --all`. The submission file must report `All pre-submission checks PASSED`.

## Architecture

This is a single-controller Python competition project, not a conventional package application.

- Edit `mayamoho/bot.py` as the single source for the default `bot.py` and both release copies. It defines `P` tunable constants and `SkyFleetController`.
- `SkyFleetController` is called first to `select_fleet(config)`, then a new instance receives the finalized config and makes one `decide(state)` call per tick. `decide()` must return a plain `list`; `plan()` is the real implementation and `fallback()` is a last-resort safety path.
- `Env` caches the forecast and flight model. `leg()` and `sim()` predict motion, battery drain, hazards, and arrival ticks. `search()` builds multi-stop tours, `assign()` resolves competing drone bids, and `act()`/`move()` emit engine actions.
- `skyfleet/engine.py` is the deterministic simulation implementation. `skyfleet/scoring.py` implements the score, `skyfleet/security.py` validates submission source, and `skyfleet/validator.py` validates drafts and actions.
- `skyfleet/helpers.py` contains public constants and geometry/battery helpers allowed for submitted code.
- `scenarios/*.json` are the public maps. `mayamoho/maps/` contains additional development, validation, clone, vault, and other tuning data when present.
- `viewer/index.html` is an offline replay viewer. `run.py --view` writes `viewer/replay.json`; `--save-replay` writes a replay for Compare Mode.
- `work/`, `work/cache/`, and earlier `work/v*.py` files are experiment artifacts. They are not authoritative source and may be regenerated or stale.

## Controller contract and submission restrictions

The submitted controller must contain `class SkyFleetController` with `__init__(self, config)` and `decide(self, state)`. `select_fleet(self, config)` is optional.

- `select_fleet()` must return `None` or a plain list of `{"drone_class": "SCOUT|RUNNER|HEAVY", "home_hub": "<id>"}` dicts within budget and fleet-size limits.
- `run.py` creates the draft instance and the final game instance separately. Do not rely on state copied from `select_fleet()` into `__init__()`.
- Return at most one action per drone. Unknown drone IDs, duplicate actions, malformed coordinates, invalid hub proximity, and invalid loads/deliveries produce invalid actions or fatal scenario errors as described in `docs/API_REFERENCE.md`.
- Keep submitted code deterministic. Fixed seeded randomness belongs in `__init__()`; avoid sets or dict iteration with unstable tie-breaking.
- Do not modify `skyfleet/`, `scenarios/`, `run.py`, or `viewer/`. Official judging uses the organizer's copies of these files.
- Only the documented imports are allowed. In particular, submission code must use `from skyfleet.helpers import ...` or `import skyfleet.helpers as h`, and must not use blocked builtins, dynamic `getattr`, dunders, or file/system APIs. See `docs/API_REFERENCE.md` for the exact AST and runtime rules.
- Runtime limits are 5,000 ms for initialization plus drafting, 30,000 ms total `decide()` CPU per scenario, and 2,000 ms for a single tick wall-clock call.

## Code conventions and invariants

- Put tunable strategy numbers in `P`; keep the code and sweep scripts aligned by changing `P` rather than embedding independent constants.
- Use `P["BEAM"]`, `P["DEPTH"]`, `P["CAND"]`, `P["POOL"]`, and `P["SHUF"]` only as bounded search controls. A change must preserve the flight-evaluation work budget (`WORK_CAP`) and CPU limits.
- Battery and return checks require safety margins. The engine rounds observed positions and applies drain before docking: preserve `DOCK = 24.95` and `DROP = 19.95` rather than replacing them with the nominal 25/20 radii.
- `Env.leg()` is the route authority for storm/NFZ-aware flight estimates. Do not replace it with direct Euclidean routing in code that dispatches a drone or guarantees a homeward return.
- A trip is only viable if the final return to a hub retains `RES + RESF * drain` battery. Rejecting or rescuing unsafe cargo is preferable to a delivery that loses a drone.
- Re-plan loaded drones every tick. Closure changes and newly announced hazards can invalidate an earlier route.
- Use stable identifiers (`order["id"]`, `drone["id"]`, hub IDs) for sorting and tie-breaking.
- Add `debug_label` strings to emitted actions when useful for replay diagnosis; labels have no scoring effect. Tests and the viewer commonly use labels such as `drop_*`, `load_x*`, `scan_*`, `via_*`, `rescue_*`, `home_*`, and `fallback`.
- Existing tests are physics and safety regressions, not just score assertions. Changes should keep public-map crashes, NFZ violations, and invalid actions at zero.

## Evaluation workflow

- For any controller edit: copy `bot.py` before tuning, run a broad score first, run `-m unittest discover -s tests`, diagnose any crash/NFZ change, then run held-out confirmation.
- Accept tuning changes only when tests pass and the improvement exceeds benchmark noise or the change improves safety/simplicity. `PLAN.md` documents prior evidence and known weak areas.
- Use `py -B tools/bench.py --set hold` only for final confirmation, never for tuning.
