"""Drone-ticks spent drained at a hub without power. python -B mayamoho/tools/stranded.py bot.py map.json... (offline tool)"""
import json, math, sys, types, collections
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from skyfleet.engine import SimulationEngine
def go(job):
    bot, path = job
    m = types.ModuleType("b"); exec(compile(Path(bot).read_text(encoding="utf-8"), "bot", "exec"), m.__dict__)
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig")); cfg = SimulationEngine(sc, False).get_init_config()
    e = SimulationEngine(sc, False, m.SkyFleetController(cfg).select_fleet(cfg)); c = m.SkyFleetController(e.get_init_config())
    n = 0; land = []; was = {}
    for t in range(240):
        o = e.get_observation(); a = {q["drone_id"]: q for q in c.decide(o)}
        for d in o["drones"]:
            s = False
            for h in o["hubs"]:
                if h["power_status"] == "OUTAGE" and math.dist((d["x"], d["y"]), (h["x"], h["y"])) <= 25 and d["battery"] < .35 * d["max_battery"]:
                    s = True; n += 1
                    if not was.get(d["id"]): land.append((t, d["id"], h["id"], round(d["battery"] / d["max_battery"], 2), h["blackout_end"], was.get(d["id"] + "l")))
            was[d["id"]] = s; was[d["id"] + "l"] = a.get(d["id"], {}).get("debug_label")
        e.step(list(a.values()))
    return f"{sc['id']} score {e.get_score()['total_score']} stranded drone-ticks {n} | arrivals {land[:9]}"
if __name__ == "__main__":
    with ProcessPoolExecutor(5) as p:
        for r in p.map(go, [(b, q) for q in sys.argv[2:] for b in sys.argv[1].split(",")]): print(r)
