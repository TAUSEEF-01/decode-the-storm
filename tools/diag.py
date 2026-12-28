"""Where does the score go? Usage: py -B tools/diag.py bot.py map.json [K=V ...]  (offline tool)"""
import collections
import json
import math
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench import val  # noqa: E402
from skyfleet.engine import SimulationEngine  # noqa: E402
from skyfleet.scoring import PRIORITY_WEIGHTS as PW  # noqa: E402

bot, path = sys.argv[1:3]
mod = types.ModuleType("skyfleet_bot")
exec(compile(Path(bot).read_text(encoding="utf-8"), bot, "exec"), mod.__dict__)
mod.P.update({k: val(v) for k, v in (a.split("=", 1) for a in sys.argv[3:])})
sc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
cfg = SimulationEngine(sc, record_replay=False).get_init_config()
eng = SimulationEngine(sc, record_replay=False, fleet_draft=mod.SkyFleetController(cfg).select_fleet(cfg))
ctrl = mod.SkyFleetController(eng.get_init_config())
use, loads = {}, collections.Counter()
for t in range(240):
    acts = ctrl.decide(eng.get_observation())
    by = {a["drone_id"]: a for a in acts}
    cargo = {d["id"]: len(d["cargo"]) for d in eng.drones}
    eng.step(acts)
    for d in eng.drones:
        s = d["status"]
        if s == "MOVING":
            s = "fly_loaded" if cargo[d["id"]] else "fly_empty"
        use.setdefault(d["drone_class"], collections.Counter())[s] += 1
        if by.get(d["id"], {}).get("type") == "LOAD":
            loads[len(by[d["id"]]["order_ids"])] += 1
r = eng.get_score()
print(sc["id"], r["total_score"], r["components"], "eff_raw", r["stats"]["efficiency_raw"])
for c, u in use.items():
    n = sum(u.values())
    print(f"  {c:<7} x{n // 240}", {k: f"{v / n:.0%}" for k, v in u.most_common()})
print("  batch sizes", dict(sorted(loads.items())))
tot = sum(o["base_reward"] * PW[o["priority"]] for o in eng._all_orders)
for key in ("priority", "wclass"):
    g = collections.defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0])
    for o in eng._all_orders:
        k = o["priority"] if key == "priority" else ("<=4" if o["weight"] <= 4 else "<=7.5" if o["weight"] <= 7.5 else ">7.5")
        v = o["base_reward"] * PW[o["priority"]]
        g[k][0] += 1
        g[k][2] += v / tot
        if o["status"] == "DELIVERED":
            g[k][1] += 1
            g[k][3] += v * o["delivered_freshness"] / tot
            g[k][4] += v * (1 - o["delivered_freshness"]) / tot
    for k, a in sorted(g.items()):
        print(f"  {k:<9} delivered {a[1]:3}/{a[0]:<3} value share {a[2]:.2f} earned {a[3]:.2f} lost to decay {a[4]:.3f}")
