"""Generate synthetic private-style maps (deterministic). Offline tool, never submitted.

    py -B tools/gen_maps.py            # writes work/maps/{tune,hold}/*.json

Distributions are fitted to the four public JSON files (reward, deadline, weight,
distance, spawn window) and stretched along the axes the guide announces for the
private suite: tight budget, heavy cargo, pad shortage, rotating blackouts,
hub-and-spoke relays, larger recon zones, 145-205 orders.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILES = [
    # name, budget, hubs, pads, orders, (S,R,H) weight mix, (std,urg,crit), far, blackouts, recon, wind, perish
    ("tight", 800, 3, (2, 3), 165, (.45, .30, .25), (.42, .35, .23), 0.0, 0, 1, 12, .25),
    ("heavy", 1050, 3, (2, 3), 160, (.25, .30, .45), (.42, .35, .23), 0.0, 0, 0, 11, .20),
    ("pads", 1000, 3, (1, 1), 175, (.50, .25, .25), (.35, .40, .25), 0.0, 1, 0, 12, .30),
    ("blackout", 1000, 4, (2, 3), 180, (.48, .28, .24), (.38, .38, .24), 0.0, 4, 1, 14, .30),
    ("spoke", 1100, 4, (2, 3), 160, (.40, .33, .27), (.44, .34, .22), 0.7, 1, 1, 13, .22),
    ("recon", 1050, 4, (2, 3), 190, (.48, .28, .24), (.35, .40, .25), 0.0, 1, 3, 15, .35),
    ("dense", 950, 3, (2, 2), 205, (.55, .25, .20), (.32, .34, .34), 0.0, 1, 1, 12, .45),
]
BIOMES = ["valley", "coastal_gale", "urban_night", "mountain_frontier", "archipelago"]


def _hubs(rng, n, spoke):
    if spoke:  # depots on one side, a central relay and a far-side hub
        pts = [(rng.uniform(120, 220), rng.uniform(200, 330)), (rng.uniform(120, 220), rng.uniform(680, 800)),
               (rng.uniform(470, 570), rng.uniform(430, 570)), (rng.uniform(800, 880), rng.uniform(350, 650))]
        return pts[:n]
    while True:
        pts = [(rng.uniform(140, 860), rng.uniform(180, 820)) for _ in range(n)]
        if min(math.dist(a, b) for i, a in enumerate(pts) for b in pts[:i]) > 340:
            return pts


def make(profile, idx, seed):
    name, budget, nh, pads, n, wmix, pmix, far, nb, nr, wind, perish = profile
    rng = random.Random(seed)
    pts = _hubs(rng, nh, far > 0)
    hubs = [{"id": f"P{i + 1}", "name": f"Hub {i + 1}", "x": round(x, 1), "y": round(y, 1),
             "charge_pads": rng.randint(*pads)} for i, (x, y) in enumerate(pts)]

    def order(oid, hub, t):
        p = rng.choices(("STANDARD", "URGENT", "CRITICAL"), pmix)[0]
        for _ in range(200):
            if far and hub["x"] < 300 and rng.random() < far:
                x, y = rng.uniform(560, 955), rng.uniform(100, 900)
            else:
                a, d = rng.uniform(0, 2 * math.pi), rng.triangular(70, 440, 230)
                x, y = hub["x"] + d * math.cos(a), hub["y"] + d * math.sin(a)
            if 45 <= x <= 955 and 45 <= y <= 955:
                break
        d = math.dist((x, y), (hub["x"], hub["y"]))
        lo, hi, add, rw, sl = {"STANDARD": (28, 50, 14, 90, .05), "URGENT": (22, 38, 12, 118, .06),
                               "CRITICAL": (18, 30, 12, 148, .07)}[p]
        dl = rng.randint(lo, hi) + (round(max(0, d - 400) * .02 * add / 12) if far else 0)
        k = rng.choices((0, 1, 2), wmix)[0]
        w = (rng.uniform(1, 4), rng.uniform(4.1, 7.5), rng.uniform(7.6, 11.5))[k]
        per = rng.random() < perish * (1.5 if p != "STANDARD" else .5)
        g = {"STANDARD": (22, 36), "URGENT": (20, 32), "CRITICAL": (18, 28)}[p]
        return {"id": oid, "x": round(x, 1), "y": round(y, 1), "hub_id": hub["id"], "origin_hub_id": hub["id"],
                "weight": round(w, 1), "priority": p, "spawn_tick": t, "deadline_tick": t + dl,
                "expire_tick": t + dl + rng.randint(*g), "base_reward": round(rw + sl * d + rng.uniform(-14, 14), 1),
                "perishable": per, "decay_rate": round(rng.uniform(.02, .035), 3) if per else 0.0}

    hidden, zones = [], []
    for z in range(nr):
        zx, zy = rng.uniform(150, 850), rng.uniform(120, 880)
        act = rng.randint(15, 60)
        zones.append({"id": f"R{z + 1}", "x": round(zx, 1), "y": round(zy, 1), "radius": 110.0,
                      "active_tick": act, "expire_tick": rng.randint(150, 200)})
        hub = min(hubs, key=lambda h: math.dist((h["x"], h["y"]), (zx, zy)))
        for _ in range(rng.randint(5, 9)):
            o = order(f"HO{len(hidden) + 1:03d}", hub, 0)
            o["x"] = round(min(955, max(45, zx + rng.uniform(-70, 70))), 1)
            o["y"] = round(min(955, max(45, zy + rng.uniform(-70, 70))), 1)
            o["recon_zone_id"] = f"R{z + 1}"
            o["rel_deadline"], o["rel_expire"] = o.pop("deadline_tick"), o.pop("expire_tick")
            o.pop("spawn_tick")
            hidden.append(o)
    hw = [rng.uniform(.7, 1.3) for _ in hubs]
    if far:
        hw = [1.5 if h["x"] < 300 else .4 for h in hubs]
    spawns = sorted(rng.randint(0, 205) if rng.random() < .85 else rng.randint(0, 30) for _ in range(n - len(hidden)))
    orders = [order(f"O{i + 1:03d}", rng.choices(hubs, hw)[0], t) for i, t in enumerate(spawns)]

    storms = []
    for i in range(rng.randint(1, 2)):
        r = rng.uniform(72, 85)
        s = {"id": f"S{i + 1}", "x": round(rng.uniform(250, 750), 1), "y": round(rng.uniform(250, 750), 1),
             "vx": round(rng.choice((-1, 1)) * rng.uniform(1.5, 3), 1),
             "vy": round(rng.choice((-1, 1)) * rng.uniform(1.2, 2.5), 1), "radius": round(r, 1), "surges": []}
        if rng.random() < .7:
            st = rng.randint(50, 130)
            s["surges"].append({"warn_tick": st - 10, "start_tick": st, "end_tick": st + rng.randint(40, 55),
                                "surge_radius": round(r + rng.uniform(28, 38), 1)})
        storms.append(s)
    nfz = []
    for i in range(rng.randint(1, 3)):
        while True:
            x, y, r = rng.uniform(250, 750), rng.uniform(250, 750), rng.uniform(70, 92)
            if min(math.dist((x, y), (h["x"], h["y"])) for h in hubs) > r + 30:
                break
        st = rng.randint(35, 150)
        nfz.append({"id": f"NFZ-{i + 1}", "x": round(x, 1), "y": round(y, 1), "radius": round(r, 1),
                    "warn_tick": st - 15, "start_tick": st, "end_tick": st + rng.randint(55, 75)})
    bo, t = [], rng.randint(25, 70)
    for i in range(nb):
        h = hubs[(i + idx) % nh]
        e = t + rng.randint(30, 45)
        bo.append({"id": f"BO-{i + 1}", "hub_id": h["id"], "warn_tick": max(0, t - 15), "start_tick": t, "end_tick": e})
        t = e + rng.randint(0, 12)
    ws, t = [], 0
    while t < 235:
        a, m = rng.uniform(0, 2 * math.pi), rng.uniform(.75, 1.3) * wind
        ws.append({"tick": t, "vx": round(m * math.cos(a) * 2) / 2, "vy": round(m * math.sin(a) * 2) / 2})
        t += rng.randint(45, 85)
    cyc = ["SCOUT", "RUNNER", "HEAVY", "SCOUT", "RUNNER", "SCOUT"]
    cost, fleet, spent = {"SCOUT": 80, "RUNNER": 110, "HEAVY": 150}, [], 0
    for i in range(14):
        c = cyc[i % 6]
        if spent + cost[c] > budget:
            break
        spent += cost[c]
        fleet.append({"drone_class": c, "home_hub": hubs[i % nh]["id"]})
    return {"id": f"syn_{name}_{idx}", "name": f"syn {name} {idx}", "biome": BIOMES[idx % 5], "seed": seed,
            "max_ticks": 240, "fleet_budget": budget, "max_fleet_size": 14, "default_fleet": fleet, "hubs": hubs,
            "storms": storms, "wind_schedule": ws, "no_fly_zones": nfz, "hub_blackouts": bo, "recon_zones": zones,
            "orders": orders, "hidden_orders": hidden}


def main():
    for split, base, count in (("tune", 1000, 8), ("hold", 9000, 4)):
        out = ROOT / "work" / "maps" / split
        out.mkdir(parents=True, exist_ok=True)
        for pi, p in enumerate(PROFILES):
            for i in range(count):
                m = make(p, i, base + 37 * pi + i)
                (out / f"{m['id']}.json").write_text(json.dumps(m), encoding="utf-8")
    print("wrote", ROOT / "work" / "maps")


if __name__ == "__main__":
    main()
