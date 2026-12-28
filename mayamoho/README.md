# Joint fleet planner

Edit [mayamoho/bot.py](bot.py). The release script copies it to the [default runner's bot](../bot.py) and both release directories. Submit [DD-2026-8516CE15.py](../release/DD-2026-8516CE15.py).

## Build and validate

Run these commands from the repository root with Python 3.9 or newer. The first test suite exercises the source. The second exercises the generated default bot. The release check reports missing or stale copies.

```sh
python -B -m unittest discover -s mayamoho/tests -v
python -B mayamoho/tools/release.py
python -B mayamoho/tools/release.py --check
python -B -m unittest discover -s tests -v
python -B run.py --bot release/DD-2026-8516CE15.py --check --all
```

## Public results

| Scenario | Score | On time / delivered | Replay |
|---|---:|---:|---|
| Valley Ops | 690.85 | 80 / 87 | [01](replays/final_pub_01.json) |
| Gale Corridor | 690.57 | 100 / 108 | [02](replays/final_pub_02.json) |
| Cold Chain Surge | 735.94 | 108 / 113 | [03](replays/final_pub_03.json) |
| Frontier Relay | 638.44 | 74 / 78 | [04](replays/final_pub_04.json) |

The weighted final is **673.80**. An earlier build reached 681.00 on these four maps but scored lower on simulated maps it was not tuned on (exam set 623.1 against 633.1), so this build was chosen for generalisation. All four runs passed the sandbox, timing and determinism checks with zero crashes, no-fly-zone hits or invalid actions.

## Benchmarks and recording

Use `python -B mayamoho/tools/suite.py --set pub,dev --by-type mayamoho/bot.py` for development. Keep validation and held-out sets for confirmation after choosing a candidate.

Rebuild the four replays with one invocation per scenario. In PowerShell, run the following from the repository root.

```powershell
foreach ($map in Get-ChildItem scenarios/pub_*.json) {
    $number = $map.BaseName.Split('_')[1]
    py -B run.py --bot release/DD-2026-8516CE15.py --scenario $map.BaseName --save-replay "mayamoho/replays/final_pub_$number.json" --no-snapshots
}
```

Check the timestamps and scores in the recording guide after regenerating replays.

| File | Content |
|:--|:--|
| [BEST_PLAN.md](BEST_PLAN.md) | Both plans merged |
| [EXPERIMENTS.md](EXPERIMENTS.md) | Every idea tested, with numbers, including the rejected ones |
| [video/SCRIPT.md](video/SCRIPT.md), [video/slides.html](video/slides.html) | Narrator script and slides |
| `replays/` | Replays used in the video |
| `tools/`, `tests/` | Map generator, paired comparison, diagnostic tools and 22 source tests |
