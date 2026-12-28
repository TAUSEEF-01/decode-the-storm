"""Why did points get lost? Every order's lost points, sorted by reason. python -B mayamoho/tools/fails.py bot.py map.json... (offline tool)"""
import collections, json, math, sys, types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from skyfleet.engine import SimulationEngine
PW = {"STANDARD": 1, "URGENT": 2, "CRITICAL": 4}
CAP, SPD = {"SCOUT": 4., "RUNNER": 7.5, "HEAVY": 16.}, {"SCOUT": 42, "RUNNER": 32, "HEAVY": 22}
def go(job):
    bot, path = job
    m = types.ModuleType("b"); exec(compile(Path(bot).read_text(encoding="utf-8"), "bot", "exec"), m.__dict__)
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig")); cfg = SimulationEngine(sc, False).get_init_config()
    e = SimulationEngine(sc, False, m.SkyFleetController(cfg).select_fleet(cfg)); c = m.SkyFleetController(e.get_init_config())
    H = {h["id"]: h for h in e.hubs}
    T = sum(o["base_reward"] * PW[o["priority"]] for o in e._all_orders)
    ready = collections.Counter()  # order -> ticks a charged, fitting drone sat at its hub while on-time delivery was still possible
    for t in range(240):
        e.step(c.decide(e.get_observation()))
        idle = [(d, next((h["id"] for h in e.hubs if math.dist((d["x"], d["y"]), (h["x"], h["y"])) <= 25), None)) for d in e.drones
                if d["status"] in ("DOCKED", "CHARGING", "WAITING_PAD") and not d["cargo"]]
        for o in e._all_orders:
            if o["status"] == "AVAILABLE":
                h = H[o["hub_id"]]; q = math.dist((o["x"], o["y"]), (h["x"], h["y"]))
                for d, at in idle:
                    n = (q - 20) / SPD[d["drone_class"]]
                    if at == o["hub_id"] and o["weight"] <= CAP[d["drone_class"]] and t + 2 + n <= o["deadline_tick"] and d["battery"] > .6 * d["max_battery"]:
                        ready[o["id"]] += 1; break
    L, N = collections.Counter(), collections.Counter()
    for o in e._all_orders:
        v = 700 * o["base_reward"] * PW[o["priority"]] / T
        p = o["priority"][:4]
        if o["status"] == "DELIVERED":
            f = o["delivered_freshness"]
            if o["delivered_tick"] > o["deadline_tick"]: L["late"] += v * f * .68; N["late"] += 1
            if f < 1: L["freshness"] += v * (1 - f); N["freshness"] += 1
        else:
            r = ("hidden never found" if o["status"] == "HIDDEN" else "heavy >7.5kg" if o["weight"] > 7.5 else "still open at end" if o["status"] in ("AVAILABLE", "LOADED")
                 else "refused, drone was ready" if ready[o["id"]] >= 3 else "no drone in time")
            L[f"{r} {p}"] += v; N[f"{r} {p}"] += 1
    s = e.get_score()["total_score"]
    return sc["id"], s, dict(L), dict(N)
if __name__ == "__main__":
    A, B = collections.Counter(), collections.Counter(); k = len(sys.argv) - 2
    with ProcessPoolExecutor(7) as p:
        for i, s, L, N in p.map(go, [(sys.argv[1], q) for q in sys.argv[2:]]):
            print(f"{i:<24}{s:6.1f} lost: " + ", ".join(f"{a} {b:.0f}pt/{N[a]}" for a, b in sorted(L.items(), key=lambda z: -z[1])[:7]))
            A.update(L); B.update(N)
    print("\nAVERAGE PER MAP"); [print(f"  {a:<34}{b/k:6.1f} pt  {B[a]/k:5.1f} orders") for a, b in A.most_common()]
