"""Second, independent generator of private-style maps. Offline tool, never submitted.

    python -B mayamoho/tools/gen.py      # writes mayamoho/maps/{dev,val,vault,clone}/*.json

Order statistics are the ones measured on the four public maps (see PLAN_A / IMPLEMENTATION_A).
Kept separate from tools/gen_maps.py on purpose: a change must help on both authors' maps.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "maps"
PR = ("STANDARD", "URGENT", "CRITICAL")
REWARD = {"STANDARD": (98, .045, 9), "URGENT": (112, .065, 14), "CRITICAL": (150, .07, 17)}
WINDOW = {"STANDARD": (32, 50), "URGENT": (25, 38), "CRITICAL": (21, 30)}
TIGHT = {"STANDARD": (28, 44), "URGENT": (22, 32), "CRITICAL": (18, 26)}
GRACE = {"STANDARD": (22, 36), "URGENT": (20, 32), "CRITICAL": (18, 28)}

BASE = dict(budget=(1000, 1050), pads=(3, 2, 2), orders=(150, 175), prio=(38, 36, 26), weight=(48, 27, 25), wmax=11.5,
            tight=False, far=0.0, storms=(1, 2), nfz=(1, 2), bo=0, zones=0, hidden=(6, 8), wind=(10, 15), perish=.55,
            cluster=0, home=.8)
TYPES = {
    "archi": dict(budget=(1000, 1100), pads=(3, 2, 2, 2), orders=(155, 175), wind=(14, 22), storms=(2, 2), nfz=(1, 2),
                  cluster=6, zones=1),
    "tight": dict(budget=(800, 900), pads=(2, 2, 2), orders=(165, 185)),
    "heavy": dict(budget=(1000, 1100), orders=(145, 165), weight=(27, 28, 45), wmax=15.0, prio=(42, 36, 22), perish=.4),
    "pads": dict(budget=(950, 1050), pads=(2, 1, 1, 1), orders=(170, 205), tight=True, bo=1),
    "blackout": dict(pads=(2, 2, 2), orders=(155, 180), bo=3, zones=1),
    "spoke": dict(budget=(1000, 1100), orders=(145, 165), prio=(47, 35, 18), weight=(38, 37, 25), far=.75, bo=1, zones=1,
                  perish=.42, nfz=(1, 1)),
    "recon": dict(pads=(3, 2, 2), orders=(150, 180), zones=3, hidden=(8, 14)),
}
CLONES = {
    "pub_01": dict(budget=(1000, 1000), pads=(3, 3, 3), orders=(145, 145), prio=(45, 36, 19), weight=(44, 28, 28), wmax=11.1,
                   storms=(1, 1), nfz=(1, 1), wind=(10, 12), perish=.45, fix="pub_01_valley_ops"),
    "pub_02": dict(budget=(1050, 1050), pads=(3, 3, 2, 2), orders=(155, 155), prio=(32, 45, 23), weight=(46, 29, 25),
                   wmax=11.1, storms=(2, 2), nfz=(2, 2), wind=(16, 21), perish=.57, zones=1, hidden=(6, 6),
                   fix="pub_02_gale_corridor"),
    "pub_03": dict(budget=(1000, 1000), pads=(2, 2, 1), orders=(160, 160), prio=(32, 31, 37), weight=(65, 23, 12), wmax=10.5,
                   tight=True, storms=(1, 1), nfz=(1, 1), bo=1, wind=(12, 14), perish=.72, zones=1, hidden=(6, 6), home=.7,
                   fix="pub_03_cold_chain_surge"),
    "pub_04": dict(budget=(1100, 1100), pads=(3, 2, 2), orders=(145, 145), prio=(47, 35, 18), weight=(38, 37, 25), wmax=11.5,
                   storms=(1, 1), nfz=(1, 1), bo=1, wind=(12, 15), perish=.42, zones=1, hidden=(8, 8), far=.75,
                   fix="pub_04_frontier_relay"),
}


def make(name, idx, seed):
    c = dict(BASE, **(TYPES.get(name) or CLONES[name]))
    R = random.Random(f"{name}/{idx}/{seed}")
    u, ri = R.uniform, R.randint
    fixed = None
    if c.get("fix"):
        fixed = json.loads((OUT.parent.parent / "scenarios" / f"{c['fix']}.json").read_text(encoding="utf-8-sig"))
    pads = list(c["pads"])
    if fixed:
        pts = [(h["x"], h["y"]) for h in fixed["hubs"]]
    elif c["far"]:
        pts = [(u(120, 210), u(230, 350)), (u(120, 210), u(650, 770)), (u(480, 600), u(420, 580))]
        if R.random() < .3:  # mirrored: depots in the east
            pts = [(1000 - x, y) for x, y in pts]
    else:
        while True:
            pts = [(u(150, 850), u(180, 820)) for _ in pads]
            if min(math.dist(a, b) for i, a in enumerate(pts) for b in pts[:i]) > 300:
                break
        R.shuffle(pads)
    hubs = [{"id": f"H{i + 1}", "name": f"Hub {i + 1}", "x": round(x, 1), "y": round(y, 1), "charge_pads": p}
            for i, ((x, y), p) in enumerate(zip(pts, pads))]
    centres = [(u(100, 900), u(100, 900)) for _ in range(c["cluster"])]
    far_side = sum(p[0] for p in pts) / len(pts) < 500

    def spot(h, p):
        far = c["far"] * (.52 if p == "CRITICAL" else 1.0)  # pub_04: 38% of CRITICAL go far, 72% of the rest
        if c["far"] and h is not hubs[2] and R.random() < far:
            return (u(687, 945) if far_side else u(55, 313)), u(110, 880)
        for _ in range(400):
            if centres and R.random() < .75:
                cx, cy = R.choice(centres)
                x, y = R.gauss(cx, 55), R.gauss(cy, 55)
            else:
                a, d = u(0, 2 * math.pi), u(125, 440)
                x, y = h["x"] + d * math.cos(a), h["y"] + d * math.sin(a)
            d = math.dist((x, y), (h["x"], h["y"]))
            if 45 <= x <= 955 and 45 <= y <= 955 and 120 <= d <= 440:
                near = min(hubs, key=lambda q: math.dist((q["x"], q["y"]), (x, y)))
                if near is h or R.random() > c["home"] * .75:
                    return x, y
        return min(955, max(45, h["x"] + 150)), h["y"]

    def order(h, xy=None):
        p = R.choices(PR, c["prio"])[0]
        x, y = xy or spot(h, p)
        d = math.dist((x, y), (h["x"], h["y"]))
        k, m, sd = REWARD[p]
        band = R.choices(((1.0, 4.0), (4.1, 7.5), (7.6, c["wmax"])), c["weight"])[0]
        win = (TIGHT if c["tight"] else WINDOW)[p]
        per = p != "STANDARD" and R.random() < c["perish"]
        dl = ri(*win) + (round(.022 * d) if c["far"] else 0)
        return {"x": round(x, 1), "y": round(y, 1), "hub_id": h["id"], "origin_hub_id": h["id"], "weight": round(u(*band), 1),
                "priority": p, "deadline_tick": dl, "expire_tick": dl + ri(*GRACE[p]),
                "base_reward": round(k + m * d + u(-1.7, 1.7) * sd, 1), "perishable": per,
                "decay_rate": round(u(.02, .035), 3) if per else 0.0}

    zones, hidden = [], []
    for z in range(c["zones"] if c["zones"] < 3 else ri(2, 3)):
        zx, zy = u(120, 880), u(120, 880)
        if fixed:
            zx, zy = fixed["recon_zones"][z]["x"], fixed["recon_zones"][z]["y"]
        elif c["far"]:
            zx = u(780, 900) if far_side else u(100, 220)
        zones.append({"id": f"R{z + 1}", "x": round(zx, 1), "y": round(zy, 1), "radius": 90.0, "active_tick": ri(20, 45),
                      "expire_tick": ri(170, 200)})
        h = min(hubs, key=lambda q: math.dist((q["x"], q["y"]), (zx, zy)))
        for _ in range(ri(*c["hidden"])):
            o = order(h, (min(955, max(45, zx + u(-50, 50))), min(955, max(45, zy + u(-50, 50)))))
            o["rel_deadline"], o["rel_expire"] = ri(24, 38), 0
            o["rel_expire"] = o["rel_deadline"] + ri(22, 34)
            del o["deadline_tick"], o["expire_tick"]
            hidden.append(dict(o, id=f"HO{len(hidden) + 1:03d}", recon_zone_id=f"R{z + 1}"))
    n = max(ri(*c["orders"]) - len(hidden), 120)
    burst = ri(10, 170)
    spawns = sorted(ri(0, 205) if R.random() < .85 else burst + ri(0, 20) for _ in range(n))
    hw = [u(.7, 1.3) for _ in hubs]
    if c["far"]:
        hw = [1.0, .85, .3]
    orders = []
    for i, t in enumerate(spawns):
        o = order(R.choices(hubs, hw)[0])
        o.update(id=f"O{i + 1:03d}", spawn_tick=t, deadline_tick=o["deadline_tick"] + t, expire_tick=o["expire_tick"] + t)
        orders.append(o)

    storms = []
    for i in range(ri(*c["storms"])):
        a, v, r = u(0, 2 * math.pi), u(2.4, 3.6), u(74, 84)
        s = {"id": f"S{i + 1}", "x": round(u(300, 700), 1), "y": round(u(280, 720), 1), "vx": round(v * math.cos(a), 1),
             "vy": round(v * math.sin(a), 1), "radius": round(r, 1), "surges": []}
        if R.random() < .7:
            st = ri(50, 140)
            s["surges"] = [{"warn_tick": st - 10, "start_tick": st, "end_tick": st + ri(42, 52), "surge_radius": round(r + u(28, 36), 1)}]
        storms.append(s)
    nfz = []
    for i in range(ri(*c["nfz"])):
        for _ in range(500):
            x, y, r = u(280, 720), u(280, 720), u(72, 90)
            if min(math.dist((x, y), p) for p in pts) > r + 28:
                break
        st = ri(40, 145)
        nfz.append({"id": f"NFZ-{i + 1}", "x": round(x, 1), "y": round(y, 1), "radius": round(r, 1), "warn_tick": st - 15,
                    "start_tick": st, "end_tick": st + ri(58, 72)})
    bo, t = [], ri(30, 95)
    order_h = list(range(len(hubs)))
    R.shuffle(order_h)
    for i in range(c["bo"]):
        e = t + ri(35, 46)
        bo.append({"id": f"BO-{i + 1}", "hub_id": hubs[order_h[i % len(hubs)]]["id"], "warn_tick": max(0, t - 15), "start_tick": t,
                   "end_tick": e})
        t = e + ri(-10, 20)
    wind, t = [], 0
    while t < 230:
        a, m = u(0, 2 * math.pi), u(*c["wind"])
        wind.append({"tick": t, "vx": round(2 * m * math.cos(a)) / 2, "vy": round(2 * m * math.sin(a)) / 2})
        t += ri(45, 85)
    budget = ri(c["budget"][0] // 10, c["budget"][1] // 10) * 10
    fleet = [{"drone_class": k, "home_hub": hubs[i % len(hubs)]["id"]}
             for i, k in enumerate(["RUNNER", "SCOUT", "HEAVY", "SCOUT", "RUNNER", "SCOUT"])]
    return {"id": f"{name}_{idx}", "name": f"{name} {idx}", "biome": "archipelago", "seed": idx, "max_ticks": 240,
            "fleet_budget": budget, "max_fleet_size": 14, "default_fleet": fleet, "hubs": hubs, "storms": storms,
            "wind_schedule": wind, "no_fly_zones": nfz, "hub_blackouts": bo, "recon_zones": zones, "orders": orders,
            "hidden_orders": hidden}


def main():
    for split, names, count, seed in (("dev", TYPES, 4, 11), ("val", TYPES, 4, 22), ("vault", TYPES, 6, 33), ("clone", CLONES, 5, 44)):
        d = OUT / split
        d.mkdir(parents=True, exist_ok=True)
        for name in names:
            for i in range(count):
                (d / f"{name}_{i}.json").write_text(json.dumps(make(name, i, seed)), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
