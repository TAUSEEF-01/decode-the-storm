"""Paired comparison of bots and settings on many maps. Offline tool, never submitted.

    python -B mayamoho/tools/suite.py --set pub,dev  work/v4.py  "work/v4.py LAM=0.08"  mayamoho/bot_dev.py
    python -B mayamoho/tools/suite.py --set dev --by-type --detail  bot.py

The first entry is the reference. For each entry: the 0.70*avg + 0.30*min score per set, the mean paired
change with its standard error, a simulated Private Final (one random map per type, 2000 draws) and
incidents. Finished runs are cached in mayamoho/out by content hash.
Sets: pub, clone, dev, val, vault (this folder); tune, hold (teammate's generator). "tune:0-3" keeps indexes 0..3.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import random
import re
import sys
import time
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from skyfleet.engine import SimulationEngine  # noqa: E402
from skyfleet.security import build_safe_builtins  # noqa: E402
from skyfleet.validator import validate_fleet_draft  # noqa: E402

MINE = ROOT / "mayamoho" / "maps"
SETS = {"pub": ROOT / "scenarios", "tune": ROOT / "work/maps/tune", "hold": ROOT / "work/maps/hold",
        **{k: MINE / k for k in ("clone", "dev", "val", "vault", "fresh", "fresh2", "edge", "exam")}}
CACHE = ROOT / "mayamoho" / "out" / "cache"


def run(job):
    src, path, over = job
    mod = types.ModuleType("skyfleet_bot")
    sys.modules["skyfleet_bot"] = mod
    mod.__dict__["__builtins__"] = build_safe_builtins()
    exec(compile(src, "bot", "exec"), mod.__dict__)
    look = over.get("_look", 0)  # diagnosis only: show orders this many ticks before they spawn
    if over:
        mod.P.update({k: v for k, v in over.items() if k[0] != "_"})
    sc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    meta = SimulationEngine(sc, record_replay=False)
    t0 = time.process_time()
    draft = mod.SkyFleetController(meta.get_init_config()).select_fleet(meta.get_init_config())
    if draft is not None:
        assert type(draft) is list
        draft, errs = validate_fleet_draft(draft, meta.fleet_budget, meta.max_fleet_size, {h["id"] for h in meta.hubs})
        assert not errs, errs
    eng = SimulationEngine(sc, record_replay=False, fleet_draft=draft)
    ctrl = mod.SkyFleetController(eng.get_init_config())
    init, cpu, worst = time.process_time() - t0, 0.0, 0.0
    for _ in range(eng.max_ticks):
        obs = eng.get_observation()
        if look:
            keys = ("id", "x", "y", "hub_id", "origin_hub_id", "weight", "priority", "spawn_tick", "deadline_tick", "expire_tick",
                    "base_reward", "perishable", "decay_rate", "first_loaded_tick", "status", "assigned_drone")
            obs["orders"] += [dict({k: o[k] for k in keys}, status="AVAILABLE", _rdy=o["spawn_tick"]) for o in eng._all_orders
                              if o["status"] == "PENDING" and o["spawn_tick"] <= eng.tick + look]
        a = time.process_time()
        acts = ctrl.decide(obs)
        b = time.process_time() - a
        cpu, worst = cpu + b, max(worst, b)
        assert type(acts) is list
        eng.step(acts)
    s, f = eng.get_score(), eng.fleet_summary
    st = s["stats"]
    return {"id": sc["id"], "score": s["total_score"], "c": s["components"], "init": init, "cpu": cpu, "worst": worst,
            "fleet": f"{f['SCOUT']}/{f['RUNNER']}/{f['HEAVY']}", "n": st["delivered_orders"], "tot": st["total_orders"],
            "late": st["late_orders"], "cr": st["crashed_drones"], "nfz": st["nfz_violations"], "inv": st["invalid_actions"],
            "err": len(getattr(ctrl, "errors", []))}


def parse(v):
    try:
        return json.loads(v)
    except ValueError:
        return v


def kind(p):
    return re.sub(r"_\d+$", "", p.stem)


def final(xs):
    return .7 * sum(xs) / len(xs) + .3 * min(xs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="pub,dev")
    ap.add_argument("--by-type", action="store_true")
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--only", default="", help="comma list of substrings of map names")
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("bots", nargs="+")
    a = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    maps = []
    for s in a.set.split(","):
        s, _, idx = s.partition(":")
        lo, _, hi = idx.partition("-")
        for p in sorted(SETS[s].glob("*.json")):
            if a.only and not any(k in p.stem for k in a.only.split(",")):
                continue
            if not idx or int(lo) <= int(p.stem.rsplit("_", 1)[1]) <= int(hi or lo):
                maps.append((s, p))
    names = list(dict.fromkeys(s for s, _ in maps))
    pool, table = ProcessPoolExecutor(a.workers), []
    for b in a.bots:
        f, *kv = b.split()
        over = {k: parse(v) for k, v in (x.split("=", 1) for x in kv)}
        src = (ROOT / f).read_text(encoding="utf-8-sig")
        line = []
        for _, p in maps:
            h = hashlib.sha1((src + json.dumps(over, sort_keys=True)).encode() + p.read_bytes()).hexdigest()
            c = CACHE / f"{h}.json"
            line.append((c, None if c.exists() else pool.submit(run, (src, str(p), over))))
        table.append((b, line))
    base = None
    for b, line in table:
        rs = []
        for c, job in line:
            if job is not None:
                c.write_text(json.dumps(job.result()), encoding="utf-8")
            rs.append(json.loads(c.read_text(encoding="utf-8")))
        sc = [r["score"] for r in rs]
        base = base or sc
        df = [x - y for x, y in zip(sc, base)]
        m = sum(df) / len(df)
        se = math.sqrt(sum((x - m) ** 2 for x in df) / max(1, len(df) - 1) / len(df))
        parts = " ".join(f"{s} {final([x for x, q in zip(sc, maps) if q[0] == s]):.1f}" for s in names)
        g = collections.defaultdict(list)
        for x, (s, p) in zip(sc, maps):
            if s != "pub":
                g[kind(p)].append(x)
        priv = ""
        if g:
            R = random.Random(1)
            d = sorted(final([R.choice(v) for v in g.values()]) for _ in range(2000))
            priv = f"| private {d[200]:.0f}/{d[1000]:.0f}/{d[1800]:.0f} "
        print(f"{b[-52:]:<52} | {parts} {priv}| avg {sum(sc) / len(sc):.1f} change {m:+.1f} +-{se:.1f} | cr {sum(r['cr'] for r in rs)} nfz "
              f"{sum(r['nfz'] for r in rs)} inv {sum(r['inv'] for r in rs)} err {sum(r['err'] for r in rs)} | cpu avg "
              f"{sum(r['cpu'] for r in rs) / len(rs):.1f} max {max(r['cpu'] for r in rs):.1f} tick {max(r['worst'] for r in rs):.2f}s", flush=True)
        if a.by_type:
            dg = collections.defaultdict(list)
            for x, y, (s, p) in zip(sc, df, maps):
                dg[kind(p)[:14]].append((x, y))
            print("    " + "  ".join(f"{k} {len(v)}x {sum(x for x, _ in v) / len(v):.0f}({sum(y for _, y in v) / len(v):+.1f})" for k, v in dg.items()))
        if a.detail:
            for r in rs:
                k = r["c"]
                print(f"    {r['id']:<26}{r['score']:7.1f} val {k['delivery_value']:5.1f} sla {k['ontime_sla']:5.1f} eff {k['energy_efficiency']:5.1f} "
                      f"safe {k['fleet_safety']:5.1f} early {k['early_bonus']:4.1f} | {r['n']:3}/{r['tot']} late {r['late']:2} cr {r['cr']} nfz "
                      f"{r['nfz']} inv {r['inv']} | cpu {r['cpu']:4.1f} {r['worst']:.2f} | {r['fleet']}")
    pool.shutdown()


if __name__ == "__main__":
    main()
