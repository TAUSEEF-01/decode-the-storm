"""Compare two bots only on maps where they draft a different fleet. python -B mayamoho/tools/changed.py old.py new.py dir... (offline tool)"""
import collections, hashlib, json, math, re, sys, types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from suite import CACHE, ROOT, SimulationEngine, run
def draft(src, p):
    m = types.ModuleType("b"); exec(compile(src, "b", "exec"), m.__dict__)
    c = SimulationEngine(json.loads(p.read_text(encoding="utf-8-sig")), False).get_init_config()
    return m.SkyFleetController(c).select_fleet(c)
def cached(job):
    src, p = job; f = CACHE / (hashlib.sha1((src + "{}").encode() + Path(p).read_bytes()).hexdigest() + ".json")
    if not f.exists(): f.write_text(json.dumps(run((src, p, {}))), encoding="utf-8")
    return json.loads(f.read_text(encoding="utf-8"))
if __name__ == "__main__":
    a, b = (Path(x).read_text(encoding="utf-8-sig") for x in sys.argv[1:3]); M = [p for d in sys.argv[3:] for p in sorted(Path(d).glob("*.json"))]
    D = [p for p in M if draft(a, p) != draft(b, p)]
    with ProcessPoolExecutor(7) as pool: R = list(pool.map(cached, [(s, str(p)) for p in D for s in (a, b)]))
    G = collections.defaultdict(list)
    for p, x, y in zip(D, R[::2], R[1::2]): G[p.parent.name + "/" + re.sub(r"_\d+$", "", p.stem)].append((y["score"] - x["score"], x["score"], y["score"], x["fleet"], y["fleet"], y["cr"] + y["nfz"] + y["inv"]))
    allv = [v[0] for g in G.values() for v in g]
    for k, g in sorted(G.items()): print(f"{k:<24} {len(g)}x change {sum(v[0] for v in g)/len(g):+6.1f}  worst {min(v[1] for v in g):.0f} -> {min(v[2] for v in g):.0f}  fleet {g[0][3]} -> {g[0][4]}  incidents {sum(v[5] for v in g)}")
    m = sum(allv) / len(allv); se = math.sqrt(sum((v - m) ** 2 for v in allv) / max(1, len(allv) - 1) / len(allv))
    print(f"{len(D)} of {len(M)} maps get another fleet: {m:+.1f} +- {se:.1f} on those, {sum(allv)/len(M):+.1f} over all")
