"""Trace valuable orders that a ready drone did not take. python -B mayamoho/tools/refused.py bot.py map.json (offline tool)"""
import json, math, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from skyfleet.engine import SimulationEngine
CAP, SPD = {"SCOUT": 4., "RUNNER": 7.5, "HEAVY": 16.}, {"SCOUT": 42, "RUNNER": 32, "HEAVY": 22}
bot, path = sys.argv[1:3]
m = types.ModuleType("b"); exec(compile(Path(bot).read_text(encoding="utf-8"), "bot", "exec"), m.__dict__)
sc = json.loads(Path(path).read_text(encoding="utf-8-sig")); cfg = SimulationEngine(sc, False).get_init_config()
e = SimulationEngine(sc, False, m.SkyFleetController(cfg).select_fleet(cfg)); c = m.SkyFleetController(e.get_init_config())
H = {h["id"]: h for h in e.hubs}; log = {}
for t in range(240):
    o_ = e.get_observation(); acts = c.decide(o_)
    where = {k: (i, q, h) for i, tr in c.jplan.items() for q, (h, seq) in enumerate(tr) for k in seq}
    for o in e._all_orders:
        if o["status"] == "AVAILABLE" and o["priority"] != "STANDARD" and o["weight"] <= 7.5:
            h = H[o["hub_id"]]; q = math.dist((o["x"], o["y"]), (h["x"], h["y"])); rd = []
            for d in e.drones:
                if d["status"] in ("DOCKED", "CHARGING", "WAITING_PAD") and not d["cargo"] and o["weight"] <= CAP[d["drone_class"]] and math.dist((d["x"], d["y"]), (h["x"], h["y"])) <= 25:
                    if t + 2 + (q - 20) / SPD[d["drone_class"]] <= o["deadline_tick"] and d["battery"] > .6 * d["max_battery"]:
                        s0 = (t, d["x"], d["y"], round(d["battery"], 3), c.hid[h["id"]], 0.0)
                        r = None
                        ob = next((v for v in [c.book.get(o["id"])] if v), None)
                        if ob and d["id"] in c.jd:
                            r = c.trip(c.jd[d["id"]], s0, c.hid[h["id"]], (o["id"],), -2)
                        L = c.L
                        rd.append(f"{d['id']} {d['battery']/d['max_battery']:.0%} " + (f"pts {r[0]:.1f} time -{(L[min(r[1][0],240)]-L[t]):.1f} until t{r[1][0]} {r[2]}" if r else "infeasible"))
            if rd: log.setdefault(o["id"], []).append(f"   t{t} plan {where.get(o['id'])} | " + "; ".join(rd[:3]))
    e.step(acts)
n = 0
for o in e._all_orders:
    if o["status"] not in ("DELIVERED",) and len(log.get(o["id"], [])) >= 3 and n < 6:
        n += 1; h = H[o["origin_hub_id"]]
        print(o["id"], o["priority"], f"w {o['weight']} dist {math.dist((o['x'],o['y']),(h['x'],h['y'])):.0f} hub {h['id']} spawn {o['spawn_tick']} deadline {o['deadline_tick']} expire {o['expire_tick']} perish {o['perishable']} {o['status']}")
        L = log[o["id"]]; print("\n".join(L[:3] + ["   ..."] + L[-2:]))
