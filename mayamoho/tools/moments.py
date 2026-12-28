"""List the moments worth showing in the video. python -B mayamoho/tools/moments.py replay.json  (offline tool)"""
import collections, json, math, sys
r = json.load(open(sys.argv[1], encoding="utf-8"))
F, H = r["frames"], {h["id"]: h for h in r["hubs"]}
print(f"{r['scenario_name']}: score {r['final_score']['total_score']}  {r['final_score']['components']}")
s = r["final_score"]["stats"]
print(f"  delivered {s['delivered_orders']}/{s['total_orders']}, on time {s['ontime_orders']}, crashes {s['crashed_drones']}, NFZ {s['nfz_violations']}, invalid {s['invalid_actions']}")
dl = collections.defaultdict(list)
for e in r["events"]:
    if e["type"] == "DELIVERY": dl[e["drone_id"]].append(e)
rows = []
for f, g in zip(F, F[1:]):
    prev = {d["id"]: d for d in f["drones"]}
    for d in g["drones"]:
        p, lab = prev[d["id"]], d["debug_label"] or ""
        n = len(d["cargo"]) - len(p["cargo"])
        if n >= 3:
            got = [e for e in dl[d["id"]] if g["tick"] < e["tick"] < g["tick"] + 45 and e["order_id"] in d["cargo"]]
            pts = sum(e["points"] for e in got)
            rows.append((pts, g["tick"], f"batch: {d['id']} loads {n} orders ({d['payload_weight']} kg), delivers {len(got)} by tick {got[-1]['tick'] if got else '-'}, value {pts:.0f}"))
        if lab.startswith("via_") and not (p["debug_label"] or "").startswith("via_"):
            rows.append((300, g["tick"], f"recharge stop: {d['id']} flies loaded towards {lab[4:]}"))
        if lab == "hold" and p["debug_label"] != "hold" and g["tick"] < 215:
            rows.append((500, g["tick"], f"emergency hover: {d['id']} at ({d['x']},{d['y']})"))
for e in r["events"]:
    if e["type"] == "RECON_SCAN":
        rows.append((900, e["tick"], f"recon: {e['drone_id']} reveals {e['revealed_count']} hidden orders in {e['zone_id']}"))
    if e["type"] in ("HUB_BLACKOUT", "HUB_RESTORED"):
        rows.append((800, e["tick"], f"{e['type'].lower()} at {e['hub_id']}"))
    if e["type"] in ("CRASH", "NFZ_VIOLATION"):
        rows.append((9999, e["tick"], f"{e['type']}: {e['drone_id']}"))
for z in {z["id"]: z for f in F for z in f["no_fly_zones"]}.values():
    near = collections.Counter()
    for f in F[z["start_tick"]:z["end_tick"] + 1]:
        for d in f["drones"]:
            q = math.dist((d["x"], d["y"]), (z["x"], z["y"])) - z["radius"]
            if 0 < q < 14 and d["status"] == "MOVING": near[(d["id"], f["tick"] // 8 * 8)] += 1
    for (i, t), n in near.most_common(2):
        if n >= 2: rows.append((700 + n, t, f"detour: {i} skirts {z['id']} (closed ticks {z['start_tick']}-{z['end_tick']})"))
for v, t, m in sorted(sorted(rows, reverse=True)[:14], key=lambda q: q[1]):
    print(f"  tick {t:3}  {m}")
