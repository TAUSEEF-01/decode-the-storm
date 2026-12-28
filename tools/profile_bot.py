"""Profile the first N ticks of one map. Usage: py -B tools/profile_bot.py bot.py scenarios/x.json 60"""
import cProfile
import json
import pstats
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from skyfleet.engine import SimulationEngine  # noqa: E402

bot, path, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
mod = types.ModuleType("skyfleet_bot")
exec(compile(Path(bot).read_text(encoding="utf-8"), bot, "exec"), mod.__dict__)
sc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
cfg = SimulationEngine(sc, record_replay=False).get_init_config()
eng = SimulationEngine(sc, record_replay=False, fleet_draft=mod.SkyFleetController(cfg).select_fleet(cfg))
ctrl = mod.SkyFleetController(eng.get_init_config())
pr = cProfile.Profile()
for _ in range(n):
    obs = eng.get_observation()
    pr.enable()
    acts = ctrl.decide(obs)
    pr.disable()
    eng.step(acts)
pstats.Stats(pr).sort_stats("tottime").print_stats(14)
