"""Scan many maps for wasted effort. python -B mayamoho/tools/anomalies.py bot.py map.json...  (offline tool)
Reports orders that were loaded but never delivered on time, with the drone's situation when the plan broke."""
import collections, json, math, sys, types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from skyfleet.engine import SimulationEngine
PW = {"STANDARD": 1, "URGENT": 2, "CRITICAL": 4}
def go(job):
    bot, path = job
    m = types.ModuleType("b"); exec(compile(Path(bot).read_text(encoding="utf-8"), "bot", "exec"), m.__dict__)
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig")); cfg = SimulationEngine(sc, False).get_init_config()
    e = SimulationEngine(sc, False, m.SkyFleetController(cfg).select_fleet(cfg)); c = m.SkyFleetController(e.get_init_config())
    T = sum(o["base_reward"] * PW[o["priority"]] for o in e._all_orders); C = collections.Counter(); out = []; lab = {}; first = {}
    for t in range(240):
        o_ = e.get_observation(); acts = c.decide(o_)
        for a in acts:
            d = next(x for x in o_["drones"] if x["id"] == a["drone_id"]); L = (a.get("debug_label") or "").split("_")[0]
            C["ticks " + L] += 1
            if d["cargo"] and L in ("home", "hold", "unload", "charge") and lab.get(d["id"]) != L:
                w = "warn " + ",".join([z["id"] for z in o_["no_fly_zones"] if z["status"] == "WARNING"] + [s["id"] + s["surge_status"] for s in o_["storms"] if s["surge_status"] != "CALM"])
                C["broken plan: " + L] += 1; out.append(f"t{t} {d['id']} {L} bat {d['battery']:.0f}/{d['max_battery']:.0f} kg {d['payload_weight']} {w} {d['cargo']}")
            lab[d["id"]] = L
        e.step(acts)
    for o in e._all_orders:
        v = 700 * o["base_reward"] * PW[o["priority"]] / T
        if o["first_loaded_tick"] is not None and o["status"] != "DELIVERED": C["loaded, never delivered"] += 1; C["pts loaded, never delivered"] += v
        if o["status"] == "DELIVERED" and o["delivered_tick"] > o["deadline_tick"]:
            k = "late: loaded after deadline" if o["first_loaded_tick"] > o["deadline_tick"] else f"late: by 1-2 ticks" if o["delivered_tick"] - o["deadline_tick"] <= 2 else "late: more"
            C[k] += 1; C["pts " + k] += v * o["delivered_freshness"] * .68
    return sc["id"], e.get_score()["total_score"], C, out
if __name__ == "__main__":
    A = collections.Counter(); n = len(sys.argv) - 2
    with ProcessPoolExecutor(7) as p:
        for i, s, C, out in p.map(go, [(sys.argv[1], q) for q in sys.argv[2:]]):
            A.update(C)
            for x in out[:3]: print(f"{i:<20}{x}")
    print("\nPER MAP:", ", ".join(f"{k} {v/n:.2f}" for k, v in sorted(A.items()) if not k.startswith("ticks")))
    print("ticks per map:", {k[6:]: round(v / n) for k, v in A.most_common() if k.startswith("ticks")})
