# Joint planner branch

**Submit this file:** [release/DD-2026-8516CE15.py](release/DD-2026-8516CE15.py), identical to [bot.py](bot.py).
Another file with the same name exists in the top-level `release/` folder. That one is the earlier single-trip version.

Test it:

```
python run.py --bot mayamoho/release/DD-2026-8516CE15.py --all
python run.py --bot mayamoho/release/DD-2026-8516CE15.py --check --all
python run.py --bot mayamoho/release/DD-2026-8516CE15.py --scenario pub_03_cold_chain_surge --view
```

Expected: 703.83, 685.96, 706.80, 624.84, final **663.7**. No crashes, NFZ hits or invalid actions.

| File | Content |
|:--|:--|
| [BEST_PLAN.md](BEST_PLAN.md) | Both plans merged |
| [EXPERIMENTS.md](EXPERIMENTS.md) | Every idea tested, with numbers, including the rejected ones |
| [video/SCRIPT.md](video/SCRIPT.md), [video/slides.html](video/slides.html) | Narrator script and slides |
| `replays/` | Replays used in the video |
| `tools/`, `tests/` | Map generator, paired comparison, diagnosis tools, 14 tests |
