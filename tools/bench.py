"""Parallel benchmark. Offline tool, never submitted.

    py -B tools/bench.py                               # bot.py on public + tune maps
    py -B tools/bench.py --bot work/x.py --set hold
    py -B tools/bench.py --set tune --p LAM=0.3 --p RES=5   # override entries of bot.P
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from skyfleet.engine import SimulationEngine  # noqa: E402
from skyfleet.scoring import aggregate_round_scores  # noqa: E402
from skyfleet.validator import validate_fleet_draft  # noqa: E402

SETS = {"pub": ROOT / "scenarios", "tune": ROOT / "work/maps/tune", "hold": ROOT / "work/maps/hold"}
SETS.update({k: ROOT / "mayamoho/maps" / k for k in ("clone", "dev", "val", "vault")})  # teammate maps; vault = open once


def run(job):
    bot, path, over = job
    mod = types.ModuleType("skyfleet_bot")
    sys.modules["skyfleet_bot"] = mod
    exec(compile(Path(bot).read_text(encoding="utf-8-sig"), str(bot), "exec"), mod.__dict__)
    if over:
        mod.P.update(over)
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if over and "_budget" in over:
        sc["fleet_budget"] = int(sc["fleet_budget"] * over["_budget"])
    meta = SimulationEngine(sc, record_replay=False)
    ctrl = mod.SkyFleetController(meta.get_init_config())
    t0 = time.process_time()
    draft = ctrl.select_fleet(meta.get_init_config())
    if draft is not None:
        draft, errs = validate_fleet_draft(draft, meta.fleet_budget, meta.max_fleet_size, {h["id"] for h in meta.hubs})
        assert not errs, errs
    eng = SimulationEngine(sc, record_replay=False, fleet_draft=draft)
    ctrl = mod.SkyFleetController(eng.get_init_config())
    init, cpu, worst, bad = time.process_time() - t0, 0.0, 0.0, []
    for _ in range(eng.max_ticks):
        obs = eng.get_observation()
        a, w = time.process_time(), time.perf_counter()
        acts = ctrl.decide(obs)
        cpu += time.process_time() - a
        worst = max(worst, time.perf_counter() - w)
        assert type(acts) is list
        bad += eng.step(acts)
    s = eng.get_score()
    f = eng.fleet_summary
    return {"id": sc["id"], "score": s["total_score"], "c": s["components"], "st": s["stats"], "init": init, "cpu": cpu,
            "worst": worst, "fleet": f"{f['SCOUT']}/{f['RUNNER']}/{f['HEAVY']}", "bad": bad[:2]}


def bench(bot, sets, over=None, pool=None, only=()):
    jobs = [(str(bot), str(p), over) for s in sets for p in sorted(SETS[s].glob("*.json"))
            if not only or any(k in p.stem for k in only)]
    return list(pool.map(run, jobs))


def val(v):
    try:
        return json.loads(v)
    except ValueError:
        return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default=str(ROOT / "bot.py"))
    ap.add_argument("--set", default="pub,tune")
    ap.add_argument("--p", action="append", default=[])
    ap.add_argument("--only", default="", help="comma list of id substrings, e.g. _0,_1")
    ap.add_argument("-q", action="store_true")
    a = ap.parse_args()
    over = {k: val(v) for k, v in (x.split("=", 1) for x in a.p)}
    with ProcessPoolExecutor(10) as pool:
        for s in a.set.split(","):
            rs = bench(a.bot, [s], over, pool, [k for k in a.only.split(",") if k])
            if not a.q:
                for r in rs:
                    c, t = r["c"], r["st"]
                    print(f"{r['id']:<26}{r['score']:7.1f} | val {c['delivery_value']:5.1f} sla {c['ontime_sla']:5.1f} eff "
                          f"{c['energy_efficiency']:5.1f} safe {c['fleet_safety']:5.1f} early {c['early_bonus']:4.1f} | "
                          f"{t['delivered_orders']:3}/{t['total_orders']} late {t['late_orders']:2} cr {t['crashed_drones']} "
                          f"nfz {t['nfz_violations']} inv {t['invalid_actions']} rec {t['recon_scanned']}/{t['recon_total']} | "
                          f"cpu {r['cpu']:5.1f}s max {r['worst'] * 1000:4.0f}ms | {r['fleet']} {r['bad'] or ''}")
            g = aggregate_round_scores([r["score"] for r in rs])
            print(f"== {s:<5} n={len(rs)} final {g['final_score']:.2f} avg {g['avg_score']:.2f} min {g['min_score']:.2f} | crashes "
                  f"{sum(r['st']['crashed_drones'] for r in rs)} nfz {sum(r['st']['nfz_violations'] for r in rs)} inv "
                  f"{sum(r['st']['invalid_actions'] for r in rs)} | cpu max {max(r['cpu'] for r in rs):.1f}s")


if __name__ == "__main__":
    main()
