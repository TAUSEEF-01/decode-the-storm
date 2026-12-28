"""Edge-case maps: situations the normal generators never produce. python -B mayamoho/tools/edge.py  -> mayamoho/maps/edge (offline tool)"""
import copy, json, math, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen
OUT = gen.OUT / "edge"
base = lambda n, i: copy.deepcopy(gen.make(n, i, 77))
R = random.Random(9); M = {}
def rehub(m):  # keep every order at an existing hub
    ids = [h["id"] for h in m["hubs"]]
    for k, o in enumerate(m["orders"] + m["hidden_orders"]):
        if o["hub_id"] not in ids: o["hub_id"] = o["origin_hub_id"] = ids[k % len(ids)]
    for d in m["default_fleet"]:
        d["home_hub"] = ids[0]
    m["hub_blackouts"] = [b for b in m["hub_blackouts"] if b["hub_id"] in ids]
    return m
m = base("tight", 0); m["hubs"] = m["hubs"][:2]; M["two_hubs"] = rehub(m)
m = base("pads", 0); m["hubs"].append({"id": "H5", "name": "x", "x": 500.0, "y": 60.0, "charge_pads": 1}); [h.update(charge_pads=1) for h in m["hubs"]]; M["five_hubs_one_pad"] = m
m = base("archi", 0)
for s in m["storms"]: s.update(radius=125.0, surges=[{"warn_tick": 40, "start_tick": 50, "end_tick": 100, "surge_radius": 190.0}, {"warn_tick": 130, "start_tick": 140, "end_tick": 200, "surge_radius": 200.0}])
M["giant_storms"] = m
m = base("tight", 1); h = m["hubs"][0]; m["no_fly_zones"].append({"id": "NFZ-9", "x": h["x"] + 20, "y": h["y"], "radius": 80.0, "warn_tick": 45, "start_tick": 60, "end_tick": 120}); M["zone_over_hub"] = m
m = base("blackout", 0); m["hub_blackouts"] = [{"id": f"B{i}", "hub_id": h["id"], "warn_tick": 65, "start_tick": 80, "end_tick": 125} for i, h in enumerate(m["hubs"])]; M["all_hubs_dark"] = m
m = base("blackout", 1); h = m["hubs"][0]["id"]; m["hub_blackouts"] = [{"id": "B1", "hub_id": h, "warn_tick": 0, "start_tick": 5, "end_tick": 60}, {"id": "B2", "hub_id": h, "warn_tick": 55, "start_tick": 70, "end_tick": 130}, {"id": "B3", "hub_id": h, "warn_tick": 118, "start_tick": 133, "end_tick": 190}]; M["same_hub_dark_again"] = m
m = base("archi", 1); [w.update(vx=w["vx"] * 1.8, vy=w["vy"] * 1.8) for w in m["wind_schedule"]]; M["hurricane_wind"] = m
m = base("archi", 2); m["wind_schedule"] = [{"tick": t, "vx": round(24 * math.cos(t), 1), "vy": round(24 * math.sin(t), 1)} for t in range(0, 240, 12)]; M["wind_flips_fast"] = m
m = base("tight", 2); m["fleet_budget"] = 500; M["tiny_budget"] = m
m = base("recon", 0); h = m["hubs"][0]; m["recon_zones"][0].update(x=h["x"], y=h["y"], active_tick=0); m["recon_zones"][1].update(active_tick=5, expire_tick=30); M["zone_at_hub_and_short"] = m
m = base("tight", 3)
for k, o in enumerate(m["orders"]):
    if k % 4 == 0: o.update(x=[3.0, 997.0][k % 8 == 0], y=[4.0, 996.0][k % 3 == 0])
    if k % 17 == 0: h = next(h for h in m["hubs"] if h["id"] == o["hub_id"]); o.update(x=h["x"] + 5, y=h["y"])
M["corner_and_hub_targets"] = m
m = base("tight", 0); [o.update(spawn_tick=o["spawn_tick"] + 33, deadline_tick=o["deadline_tick"] + 33, expire_tick=o["expire_tick"] + 33) for o in m["orders"]]; M["orders_until_the_end"] = m
m = base("tight", 1); [o.update(deadline_tick=o["spawn_tick"] + 11, expire_tick=o["spawn_tick"] + 20) for o in m["orders"]]; M["very_short_deadlines"] = m
m = base("heavy", 0); [o.update(weight=16.0) for o in m["orders"][::2]]; M["maximum_weights"] = m
m = base("spoke", 0); m["no_fly_zones"] = [{"id": f"Z{i}", "x": x, "y": y, "radius": 95.0, "warn_tick": 0, "start_tick": 10, "end_tick": 239} for i, (x, y) in enumerate(((400, 300), (400, 520), (400, 740)))]; M["wall_of_zones"] = m
m = base("recon", 1); m["orders"] = m["orders"][:6]; M["almost_no_orders"] = m
m = base("tight", 2); m["hubs"][0].update(x=12.0, y=9.0); M["hub_in_corner"] = m
m = base("heavy", 1); m["max_fleet_size"] = 4; M["small_fleet_cap"] = m
m = base("archi", 3); m["storms"], m["no_fly_zones"], m["recon_zones"], m["hidden_orders"] = [], [], [], []; m["wind_schedule"] = [{"tick": 0, "vx": 0.0, "vy": 0.0}]; M["perfectly_calm"] = m
m = base("pads", 1); m["storms"] += [dict(copy.deepcopy(m["storms"][0]), id=f"X{i}", x=200.0 + 200 * i, y=300.0 + 150 * (i % 3), radius=90.0) for i in range(4)]; M["six_storms"] = m
for name, scenario in M.items():
    scenario["id"] = scenario["name"] = name

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, scenario in M.items():
        (OUT / f"{name}_0.json").write_text(json.dumps(scenario), encoding="utf-8")
    print(len(M), "edge maps")
