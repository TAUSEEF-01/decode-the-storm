"""Print every invalid action, crash and NFZ hit with context. python -B mayamoho/tools/bad.py bot.py map.json... (offline tool)"""
import json, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from skyfleet.engine import SimulationEngine
for path in sys.argv[2:]:
    m = types.ModuleType("b"); exec(compile(Path(sys.argv[1]).read_text(encoding="utf-8"), "bot", "exec"), m.__dict__)
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig")); cfg = SimulationEngine(sc, False).get_init_config()
    e = SimulationEngine(sc, False, m.SkyFleetController(cfg).select_fleet(cfg)); c = m.SkyFleetController(e.get_init_config()); seen = 0
    hist = {}
    for t in range(240):
        obs = e.get_observation(); acts = c.decide(obs); errs = e.step(acts); by = {a["drone_id"]: a for a in acts}
        for d in obs["drones"]:
            hist.setdefault(d["id"], []).append((t, d["x"], d["y"], d["battery"], d["cargo"], {k: v for k, v in by.get(d["id"], {}).items() if k != "drone_id"}))
        for x in errs: print(sc["id"], t, x, [h for k, h in hist.items() if k in x][0][-3:] if any(k in x for k in hist) else "")
        for ev in e.events[seen:]:
            if ev["type"] in ("CRASH", "NFZ_VIOLATION"): print(sc["id"], ev, obs["no_fly_zones"], hist[ev["drone_id"]][-4:])
        seen = len(e.events)
    print(sc["id"], e.get_score()["total_score"], "errors", c.errors[:3])
