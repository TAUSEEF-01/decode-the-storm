"""Which orders are lost and how trips are used on a map. python -B mayamoho/tools/lost.py bot.py map.json (offline tool)"""
import collections, json, math, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from skyfleet.engine import SimulationEngine
PW = {"STANDARD": 1, "URGENT": 2, "CRITICAL": 4}
bot, path = sys.argv[1:3]
m = types.ModuleType("b"); exec(compile(Path(bot).read_text(encoding="utf-8"), bot, "exec"), m.__dict__)
sc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
cfg = SimulationEngine(sc, record_replay=False).get_init_config()
e = SimulationEngine(sc, record_replay=False, fleet_draft=m.SkyFleetController(cfg).select_fleet(cfg))
c = m.SkyFleetController(e.get_init_config())
H = {h["id"]: h for h in e.hubs}
use = collections.defaultdict(collections.Counter)
at = lambda d: next((h["id"] for h in e.hubs if math.dist((d["x"], d["y"]), (h["x"], h["y"])) <= 25), None)
where = collections.Counter()
for t in range(240):
    e.step(c.decide(e.get_observation()))
    for d in e.drones:
        k = d["status"] if d["status"] != "MOVING" else ("fly_loaded" if d["cargo"] else "fly_empty")
        use[d["drone_class"]][k] += 1
        if k in ("DOCKED", "CHARGING", "WAITING_PAD"):
            where[(at(d), k)] += 1
T = sum(o["base_reward"] * PW[o["priority"]] for o in e._all_orders)
print(sc["id"], e.get_score()["total_score"], "fallback errors", len(getattr(c, "errors", [])))
for k, u in use.items():
    n = sum(u.values()); print(f"  {k} x{n//240}", {a: f"{b/n:.0%}" for a, b in u.most_common()})
print("  docked at", dict(where))
g = collections.defaultdict(lambda: [0, 0, 0., 0., 0.])
for o in e._all_orders:
    h = H[o["origin_hub_id"]]; far = "far " if math.dist((o["x"], o["y"]), (h["x"], h["y"])) > 440 else "near"
    w = "<=4  " if o["weight"] <= 4 else "<=7.5" if o["weight"] <= 7.5 else ">7.5 "
    v = 700 * o["base_reward"] * PW[o["priority"]] / T
    q = g[(o["origin_hub_id"], far, w)]; q[0] += 1; q[2] += v
    if o["status"] == "DELIVERED": q[1] += 1; q[3] += v * o["delivered_freshness"] * (1 if o["delivered_tick"] <= o["deadline_tick"] else .32)
for k, q in sorted(g.items()):
    print("  ", *k, f"delivered {q[1]:2}/{q[0]:2}  worth {q[2]:5.1f} earned {q[3]:5.1f}")
