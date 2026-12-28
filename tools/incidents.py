"""Explain crashes and NFZ hits. Usage: py -B tools/incidents.py bot.py map.json [map.json ...]"""
import json
import sys
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from skyfleet.engine import SimulationEngine  # noqa: E402


def explain(job):
    bot, path = job
    mod = types.ModuleType("skyfleet_bot")
    exec(compile(Path(bot).read_text(encoding="utf-8"), bot, "exec"), mod.__dict__)
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    cfg = SimulationEngine(sc, record_replay=False).get_init_config()
    eng = SimulationEngine(sc, record_replay=False, fleet_draft=mod.SkyFleetController(cfg).select_fleet(cfg))
    ctrl, hist, out, seen = mod.SkyFleetController(eng.get_init_config()), {}, [], 0
    for t in range(eng.max_ticks):
        obs = eng.get_observation()
        acts = {a["drone_id"]: a for a in ctrl.decide(obs)}
        for d in obs["drones"]:
            a = acts.get(d["id"], {})
            hist.setdefault(d["id"], []).append(
                f"t{t} ({d['x']:.0f},{d['y']:.0f}) bat {d['battery']:.1f} w {d['payload_weight']:.1f} "
                f"{a.get('type')} {a.get('debug_label')}")
        eng.step(list(acts.values()))
        for e in eng.events[seen:]:
            if e["type"] in ("CRASH", "NFZ_VIOLATION"):
                out.append(f"{sc['id']} {e['type']} {e['drone_id']} tick {e['tick']} "
                           f"nfz={[(z['id'], z['warn_tick'], z['start_tick']) for z in obs['no_fly_zones']]} "
                           f"storms={[(round(s['x']), round(s['y']), round(s['radius']), s['surge_status']) for s in obs['storms']]}\n    "
                           + "\n    ".join(hist[e["drone_id"]][-9:]))
        seen = len(eng.events)
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor(10) as pool:
        for res in pool.map(explain, [(sys.argv[1], p) for p in sys.argv[2:]]):
            print("\n".join(res), flush=True)
