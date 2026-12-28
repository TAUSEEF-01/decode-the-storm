"""Split drone time into useful work and kinds of waste. python -B mayamoho/tools/waste.py bot.py map.json... (offline tool)"""
import collections, json, math, sys, types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from skyfleet.engine import SimulationEngine
def go(job):
    bot, path = job
    m = types.ModuleType("b"); exec(compile(Path(bot).read_text(encoding="utf-8"), "bot", "exec"), m.__dict__)
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig")); cfg = SimulationEngine(sc, False).get_init_config()
    e = SimulationEngine(sc, False, m.SkyFleetController(cfg).select_fleet(cfg)); c = m.SkyFleetController(e.get_init_config())
    n = collections.Counter(); fl = collections.Counter()
    for t in range(240):
        a = {q["drone_id"]: q for q in c.decide(e.get_observation())}
        e.step(list(a.values()))
        for d in e.drones:
            s, lab, b = d["status"], a.get(d["id"], {}).get("debug_label", ""), d["battery"] / d["max_battery"]
            k = s
            if s == "MOVING": k = "fly loaded" if d["cargo"] else "fly empty " + ("to job" if lab[:3] == "to_" else "no job" if lab[:5] == "cover" else "other")
            elif s == "DOCKED": k = "docked " + ("full" if b > .8 else "half" if b > .35 else "LOW") + (" early" if t < 25 else " late" if t > 212 else "")
            n[k] += 1
    T = sum(n.values())
    return f"{sc['id']} {e.get_score()['total_score']}  " + ", ".join(f"{k} {v/T:.1%}" for k, v in n.most_common())
if __name__ == "__main__":
    with ProcessPoolExecutor(6) as p:
        for r in p.map(go, [(sys.argv[1], q) for q in sys.argv[2:]]): print(r)
