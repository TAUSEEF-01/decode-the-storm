"""Compare variants on many maps with paired statistics. Offline tool, never submitted.

    py -B tools/sweep.py --bot bot.py "LAM=0.2" "LAM=0.4 RES=6" "bot=work/old.py"

Each row: public final, synthetic final, then the paired mean change against the first row with
its standard error. Treat |change| < 2 x SE as noise. Results are cached by bot hash in work/cache.
A `_budget=1.1` entry scales the map budget, to measure what extra fleet would be worth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench import ROOT, SETS, aggregate_round_scores, run, val  # noqa: E402

CACHE = ROOT / "work" / "cache"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default=str(ROOT / "bot.py"))
    ap.add_argument("--set", default="pub,tune")
    ap.add_argument("--only", default="", help="substrings filtering synthetic maps")
    ap.add_argument("variants", nargs="*")
    a = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    only = [k for k in a.only.split(",") if k]
    rows = [("base", a.bot, {})]
    for v in a.variants:
        o = {k: val(x) for k, x in (kv.split("=", 1) for kv in v.split())}
        rows.append((v, o.pop("bot", a.bot), o))
    maps = [(s, p) for s in a.set.split(",") for p in sorted(SETS[s].glob("*.json"))
            if s == "pub" or not only or any(k in p.stem for k in only)]
    pool, futs = ProcessPoolExecutor(11), []
    for _, bot, o in rows:
        line = []
        for _, p in maps:
            h = hashlib.sha1(Path(bot).read_bytes() + p.read_bytes() + json.dumps(o, sort_keys=True).encode()).hexdigest()
            f = CACHE / f"{h}.json"
            line.append((f, None if f.exists() else pool.submit(run, (bot, str(p), o))))
        futs.append(line)
    base = None
    for (name, _, _), line in zip(rows, futs):
        part = []
        for f, job in line:
            if job is not None:
                f.write_text(json.dumps(job.result()), encoding="utf-8")
            part.append(json.loads(f.read_text(encoding="utf-8")))
        out = f"{name:<36}"
        for s in a.set.split(","):
            g = aggregate_round_scores([r["score"] for r, m in zip(part, maps) if m[0] == s])
            out += f"| {s} {g['final_score']:6.1f} min {g['min_score']:6.1f} "
        sc = [r["score"] for r in part]
        base = base or sc
        df = [x - y for x, y in zip(sc, base)]
        m = sum(df) / len(df)
        se = math.sqrt(sum((x - m) ** 2 for x in df) / max(1, len(df) - 1) / len(df))
        print(out + f"| mean {sum(sc) / len(sc):6.1f} change {m:+5.1f} +-{se:3.1f} | cr {sum(r['st']['crashed_drones'] for r in part)}"
              f" nfz {sum(r['st']['nfz_violations'] for r in part)} inv {sum(r['st']['invalid_actions'] for r in part)}"
              f" cpu {max(r['cpu'] for r in part):.1f}s", flush=True)
    pool.shutdown()


if __name__ == "__main__":
    main()
