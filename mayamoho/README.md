# Joint planner branch

**Submit this file:** [release/DD-2026-8516CE15.py](release/DD-2026-8516CE15.py), identical to [bot.py](bot.py).
The copy in the top-level `release/` folder is the same file. `python mayamoho/tools/release.py` keeps them identical.

Test it:

```
python run.py --bot mayamoho/release/DD-2026-8516CE15.py --all
python run.py --bot mayamoho/release/DD-2026-8516CE15.py --check --all
python run.py --bot mayamoho/release/DD-2026-8516CE15.py --scenario pub_03_cold_chain_surge --view
```

Expected: 697.41, 690.62, 729.94, 641.79, final **675.5**. No crashes, NFZ hits or invalid actions.

| File | Content |
|:--|:--|
| [BEST_PLAN.md](BEST_PLAN.md) | Both plans merged |
| [EXPERIMENTS.md](EXPERIMENTS.md) | Every idea tested, with numbers, including the rejected ones |
| [video/SCRIPT.md](video/SCRIPT.md), [video/slides.html](video/slides.html) | Narrator script and slides |
| `replays/` | Replays used in the video |
| `tools/`, `tests/` | Map generator, paired comparison, diagnosis tools, 17 tests |
