"""When are drones idle, and what is waiting then? python -B mayamoho/tools/idle.py bot.py map.json... (offline tool)"""
import collections, json, math, sys, types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from skyfleet.engine import SimulationEngine
PW = {"STANDARD": 1, "URGENT": 2, "CRITICAL": 4}
CAP = {"S": 4.0, "R": 7.5, "H": 16.0}


def go(job):
    bot, path = job
    m = types.ModuleType("b"); exec(compile(Path(bot).read_text(encoding="utf-8"), bot, "exec"), m.__dict__)
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    cfg = SimulationEngine(sc, record_replay=False).get_init_config()
    e = SimulationEngine(sc, record_replay=False, fleet_draft=m.SkyFleetController(cfg).select_fleet(cfg))
    c = m.SkyFleetController(e.get_init_config())
    T = sum(o["base_reward"] * PW[o["priority"]] for o in e._all_orders)
    B = collections.defaultdict(collections.Counter)
    for t in range(240):
        e.step(c.decide(e.get_observation()))
        b = B[t // 30]
        av = [o for o in e._all_orders if o["status"] == "AVAILABLE" and o["deadline_tick"] > t + 8]
        b["wait"] += len(av) / 30; b["wval"] += 700 * sum(o["base_reward"] * PW[o["priority"]] for o in av) / T / 30
        for d in e.drones:
            k = d["drone_class"][0]; b["n" + k] += 1
            if d["status"] in ("DOCKED", "WAITING_PAD"):
                b["i" + k] += 1
                b["fit" + k] += sum(o["weight"] <= CAP[k] for o in av)
            if d["status"] == "CHARGING" : b["c" + k] += 1
    out = [f"{sc['id']} {e.get_score()['total_score']}"]
    for q, b in sorted(B.items()):
        out.append(f"  t{q*30:3}-{q*30+29:3} waiting {b['wait']:4.1f} orders worth {b['wval']:5.1f} pts | " + " | ".join(
            f"{k} idle {b['i'+k]/b['n'+k]:4.0%} charging {b['c'+k]/b['n'+k]:4.0%} fits when idle {b['fit'+k]/max(1,b['i'+k]):4.1f}" for k in "SRH" if b["n" + k]))
    lost = collections.Counter(); val = collections.Counter()
    for o in e._all_orders:
        if o["status"] != "DELIVERED":
            w = "<=4" if o["weight"] <= 4 else "<=7.5" if o["weight"] <= 7.5 else ">7.5"
            lost[(o["priority"][:4], w)] += 1; val[(o["priority"][:4], w)] += 700 * o["base_reward"] * PW[o["priority"]] / T
    out.append("  undelivered: " + ", ".join(f"{a}{b} {n} ({val[(a, b)]:.0f}pt)" for (a, b), n in sorted(lost.items(), key=lambda z: -val[z[0]])))
    return "\n".join(out)


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as p:
        for r in p.map(go, [(sys.argv[1], q) for q in sys.argv[2:]]):
            print(r)
