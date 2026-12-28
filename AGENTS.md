# Repository Guidelines

## Project Structure & Module Organization

Decode the Storm is a deterministic drone-delivery competition simulator.

- `mayamoho/bot.py` is the current submission source. `SkyFleetController` drafts and jointly plans the fleet, `Env` models flight and hazards, and `P` contains tuning parameters.
- The default runner uses `bot.py`, a generated copy of the joint planner. Edit `mayamoho/bot.py` and rebuild before running the root tests.
- `run.py` executes scenarios and exports replays. `skyfleet/` contains the official engine, scoring, validation, and helpers. `scenarios/` holds four public JSON maps.
- `mayamoho/tests/` covers the joint planner. `mayamoho/tools/`, `mayamoho/maps/`, and `work/` support experiments. Both `release/` directories contain submission copies.
- `viewer/` contains the offline replay viewer and assets. `mayamoho/video/` and `mayamoho/replays/` contain presentation materials.
- Read `mayamoho/README.md`, `BEST_PLAN.md` and `EXPERIMENTS.md` within `mayamoho/`, plus `docs/`, before changing strategy.

## Build, Test, and Development Commands

Run from the repository root with Python 3.9+ (`python3 -B` on Linux/macOS). The project has no configured linter.

- `py -B run.py --bot mayamoho/bot.py --all` — score the joint planner on public maps.
- `py -B run.py --bot mayamoho/bot.py --scenario pub_01_valley_ops --view` — launch a replay.
- `py -B -m unittest discover -s mayamoho/tests -v` — test the joint planner.
- `py -B -m unittest discover -s tests -v` — test the default runner's copy.
- `py -B tools/bench.py --bot mayamoho/bot.py --set pub,tune` — benchmark across public and synthetic maps.

## Coding Style & Naming Conventions

Use four-space indentation, `snake_case` functions and variables, `PascalCase` classes, and uppercase constants. Centralize tunables in `P`, bound search work, preserve battery margins and hazard-aware routing, and use stable IDs or seeded randomness for deterministic tie-breaking.

## Testing Guidelines

Use standard-library `unittest`, with `test_*.py` files and `test_*` methods. Cover physics, dispatch, draft validity, edge cases, and determinism. Require zero public-map crashes, NFZ violations, and invalid actions. Reserve held-out maps for final confirmation. No numeric coverage threshold is configured.

## Commit & Pull Request Guidelines

Use imperative subjects, such as `Make both submission files the same joint planner`. Describe changes, link relevant issues, report before/after scores and validation results, and attach screenshots for visual changes.

## Submission & Agent Instructions

- Preserve organizer files and follow sandbox rules in `docs/API_REFERENCE.md`.
- Run `py -B mayamoho/tools/release.py` to synchronize all copies. Check for drift with `py -B mayamoho/tools/release.py --check`, then validate with `py -B run.py --bot release/DD-2026-8516CE15.py --check --all`.
- On `/graphify`, follow `~/.Codex/skills/graphify/SKILL.md` before proceeding.
