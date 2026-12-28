"""How high could ANY bot score? python -B mayamoho/tools/ceiling.py map.json...  (offline tool)
A: unlimited drones, each order leaves the moment it appears, on the fastest drone that can lift it, with no charging and no hazards.
B: a real budget: drone-ticks are limited, but arrival times, deadlines, charging queues and hazards are still ignored and
   two thirds of every trip cost is charged, as if every trip were shared (optimistic)."""
import json, math, sys
PW = {"STANDARD": 1, "URGENT": 2, "CRITICAL": 4}
SP = {"S": (42, 4, .9, 80), "R": (32, 7.5, 1.1, 110), "H": (22, 16, 1.5, 150)}
for f in sys.argv[1:]:
    s = json.load(open(f, encoding="utf-8-sig")); H = {h["id"]: h for h in s["hubs"]}; O = s["orders"] + s["hidden_orders"]
    T = sum(o["base_reward"] * PW[o["priority"]] for o in O); val = early = 0; items = []
    for i, o in enumerate(O):
        h = H[o["hub_id"]]; d = math.dist((h["x"], h["y"]), (o["x"], o["y"])); v = o["base_reward"] * PW[o["priority"]] / T
        back = min(math.dist((q["x"], q["y"]), (o["x"], o["y"])) for q in s["hubs"])
        win = o.get("rel_deadline", o.get("deadline_tick", 0) - o.get("spawn_tick", 0)); b = 0
        for c, (sp, cap, base, _) in SP.items():
            if o["weight"] > cap: continue
            t = max(1, math.ceil((d - 45) / (sp + 3))) + 1  # starts at the dock edge, light tailwind
            fr = max(.35, 1 - o["decay_rate"] * t) if o["perishable"] else 1
            p = v * fr * (700 + (60 * max(0, 1 - t / win) if o["priority"] != "STANDARD" else 0)); b = max(b, p)
            t2 = max(1, (d - 45) / sp) + max(1, (back - 45) / sp); e = t2 * (base + .035 * sp) + .06 * o["weight"] * t2
            items.append((p / ((t2 + 2 + e / 9) * .667), p, (t2 + 2 + e / 9) * .667, c, i))
        val += b
    best = 0
    for nh in range(8):
        for nr in range(10):
            left = s["fleet_budget"] - 150 * nh - 110 * nr
            if left < 0: continue
            cap = {"S": min(left // 80, 14 - nh - nr) * 240., "R": nr * 240., "H": nh * 240.}; done = set(); tot = 0
            for q, p, c_, c, i in sorted(items, reverse=True):
                if i not in done and cap[c] >= c_: cap[c] -= c_; done.add(i); tot += p
            best = max(best, tot)
    eff = 175 * 70 / 102  # 70 work per battery unit, far above the 40-50 any version reached
    print(f"{s['id']:<24} A unlimited drones {val + eff + 125:6.0f}   B real budget, optimistic {best + eff + 125:6.0f}")
