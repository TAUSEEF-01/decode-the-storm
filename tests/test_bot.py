"""Local tests for bot.py (standard library only, never submitted).

    py -B -m unittest discover -s tests -v
"""
from __future__ import annotations

import copy
import json
import math
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import bot  # noqa: E402
from skyfleet.engine import SimulationEngine  # noqa: E402
from skyfleet.security import validate_bot_source  # noqa: E402
from skyfleet.validator import validate_fleet_draft, validate_tick_actions  # noqa: E402


def load(name):
    return json.loads((ROOT / "scenarios" / f"{name}.json").read_text(encoding="utf-8-sig"))


def play(case, ticks=None):
    """Run one game and fail on any invalid draft or action."""
    meta = SimulationEngine(case, record_replay=False)
    draft = bot.SkyFleetController(meta.get_init_config()).select_fleet(meta.get_init_config())
    if draft is not None:
        draft, errs = validate_fleet_draft(draft, meta.fleet_budget, meta.max_fleet_size, {h["id"] for h in meta.hubs})
        assert not errs, errs
    eng = SimulationEngine(case, record_replay=False, fleet_draft=draft)
    ctrl = bot.SkyFleetController(eng.get_init_config())

    def no_fallback(st):
        raise AssertionError(f"planner raised at tick {st['tick']}")
    ctrl.fallback = no_fallback
    for _ in range(ticks or eng.max_ticks):
        acts = ctrl.decide(eng.get_observation())
        assert type(acts) is list
        errs = eng.step(acts)
        assert not errs, errs
    return eng


class Physics(unittest.TestCase):
    """The planner must agree with the engine, otherwise every battery check is worthless."""

    def test_predicted_flight_matches_engine(self):
        """Straight flights in calm weather are exact. Detours are re-planned en route and storm
        surges can start unannounced, so those are only checked for no-fly-zone hits."""
        rng, straight, detours = random.Random(11), 0, 0
        for name in ("pub_01_valley_ops", "pub_02_gale_corridor", "pub_04_frontier_relay"):
            case = load(name)
            case["orders"], case["hidden_orders"], case["recon_zones"] = [], [], []
            for start in (0, 20, 40, 100, 140, 200):
                for _ in range(8):
                    eng = SimulationEngine(case, record_replay=False)
                    for _ in range(start):
                        eng.step([])
                    env = bot.Env(eng.get_observation(), {})
                    calm = all(s["surge_status"] == "CALM" for s in eng.get_observation()["storms"])
                    d = eng.drones[rng.randrange(len(eng.drones))]
                    d["battery"] = d["max_battery"] = 1e4
                    d["x"], d["y"] = float(rng.randint(100, 900)), float(rng.randint(100, 900))
                    d["payload_weight"] = w = float(rng.randint(0, 4))
                    tx, ty = float(rng.randint(100, 900)), float(rng.randint(100, 900))
                    sp, base = d["max_speed"], d["base_drain"]
                    n, _, _, a, b, hits, way = env.leg(sp, base, d["x"], d["y"], tx, ty, bot.DROP, start)
                    if not 0 < n <= 18:  # nothing is exact beyond the 20-tick wind forecast
                        continue
                    k, keep = 0, None
                    while math.dist((d["x"], d["y"]), (tx, ty)) > bot.DROP and k < 40:
                        cx, cy, keep = env.command(sp, base, d["x"], d["y"], tx, ty, bot.DROP, start + k, keep)
                        self.assertEqual(eng.step([{"type": "MOVE", "drone_id": d["id"], "x": cx, "y": cy}]), [])
                        k += 1
                    if not calm or any(s["surge_status"] != "CALM" for s in eng.get_observation()["storms"]):
                        continue
                    self.assertLessEqual(eng.nfz_violations, hits, (name, start))
                    if way is None and keep is None:
                        self.assertLessEqual(k, n)
                        self.assertLessEqual(1e4 - d["battery"], a + b * w + 0.05)
                        straight += 1
                    else:
                        detours += 1
        self.assertGreater(straight, 40)
        self.assertGreater(detours, 0)

    def test_storm_forecast_matches_engine(self):
        eng = SimulationEngine(load("pub_02_gale_corridor"), record_replay=False)
        env = bot.Env(eng.get_observation(), {})
        for t in range(1, 21):
            eng.step([])
            for s, tr in zip(eng.storms, env.storms):
                self.assertLess(math.dist((s["x"], s["y"]), tr[t][:2]), 0.05)

    def test_dock_and_drop_radii_leave_room_for_rounding(self):
        # A drone at 25.0003 is reported as 25.000. Trusting that caused 13 invalid actions and a crash.
        self.assertLess(bot.DOCK, 25.0 - 0.001)
        self.assertLess(bot.DROP, 20.0 - 0.001)


class Draft(unittest.TestCase):
    def test_valid_for_any_budget_and_size(self):
        cfg = SimulationEngine(load("pub_01_valley_ops"), record_replay=False).get_init_config()
        ctrl = bot.SkyFleetController(cfg)
        for budget in (80, 109, 110, 230, 640, 800, 950, 1000, 1050, 1100, 2500):
            for size in (1, 5, 14):
                c = dict(copy.deepcopy(cfg), fleet_budget=budget, max_fleet_size=size)
                _, errs = validate_fleet_draft(ctrl.select_fleet(c), budget, size, {h["id"] for h in c["hubs"]})
                self.assertEqual(errs, [], (budget, size))
        self.assertIsNone(ctrl.select_fleet(dict(cfg, fleet_budget=50)))


class Dispatch(unittest.TestCase):
    def scenario(self, drop_x, closure=None):
        hub = {"id": "depot", "x": 100.0, "y": 200.0, "charge_pads": 1}
        order = {"id": "package", "hub_id": "depot", "x": drop_x, "y": 200.0, "weight": 2.0,
                 "priority": "STANDARD", "base_reward": 500, "spawn_tick": 0,
                 "deadline_tick": 100, "expire_tick": 120}
        zones = []
        if closure:
            zones.append({"id": "closed", "x": drop_x, "y": 200, "radius": 35.0,
                          "warn_tick": 0, "start_tick": closure[0], "end_tick": closure[1]})
        case = {"id": "dispatch", "hubs": [hub], "orders": [order], "no_fly_zones": zones,
                "default_fleet": [{"drone_class": "SCOUT", "home_hub": "depot"}]}
        eng = SimulationEngine(case, record_replay=False)
        return eng, bot.SkyFleetController(eng.get_init_config())

    def load_package(self, eng):
        self.assertEqual(eng.step([{"type": "LOAD", "drone_id": eng.drones[0]["id"],
                                    "hub_id": "depot", "order_ids": ["package"]}]), [])

    def test_loaded_drone_turns_back_from_closed_drop(self):
        eng, ctrl = self.scenario(275, (3, 25))
        self.load_package(eng)
        drone = eng.drones[0]
        for _ in range(2):
            self.assertEqual(eng.step([{"type": "MOVE", "drone_id": drone["id"], "x": 275, "y": 200}]), [])
        before = drone["x"]
        self.assertEqual(eng.step(ctrl.plan(eng.get_observation())), [])
        self.assertLess(drone["x"], before)
        for _ in range(40):
            self.assertEqual(eng.step(ctrl.plan(eng.get_observation())), [])
        self.assertEqual(eng.nfz_violations, 0)
        self.assertEqual(eng.get_score()["stats"]["delivered_orders"], 1)

    def test_closure_on_delivery_tick_only(self):
        # Load at 0, two clear moves at 1 and 2. DELIVER at 3 would incur an NFZ hit.
        eng, ctrl = self.scenario(190, (3, 3))
        self.load_package(eng)
        acts = ctrl.plan(eng.get_observation())
        self.assertNotEqual(acts[0]["type"], "MOVE")
        for _ in range(10):
            self.assertEqual(eng.step(acts), [])
            acts = ctrl.plan(eng.get_observation())
        self.assertEqual(eng.nfz_violations, 0)
        self.assertEqual(eng.get_score()["stats"]["delivered_orders"], 1)

    def test_airborne_pickup_pays_only_extra_travel(self):
        eng, ctrl = self.scenario(170)
        # This short job is worthwhile on arrival. The drone needs the return flight anyway.
        eng.drones[0]["x"] = 400.0
        state = eng.get_observation()
        action = ctrl.plan(state)[0]
        self.assertEqual(action["debug_label"], "to_depot")
        self.assertEqual(eng.step([action]), [])
        for _ in range(16):
            self.assertEqual(eng.step(ctrl.plan(eng.get_observation())), [])
        self.assertEqual(eng.get_score()["stats"]["delivered_orders"], 1)


class Games(unittest.TestCase):
    def test_public_maps_are_clean(self):
        for name in ("pub_01_valley_ops", "pub_02_gale_corridor", "pub_03_cold_chain_surge", "pub_04_frontier_relay"):
            st = play(load(name)).get_score()
            for metric in ("crashed_drones", "nfz_violations", "invalid_actions"):
                self.assertEqual(st["stats"][metric], 0, (name, metric))
            self.assertGreater(st["total_score"], 550, name)

    def test_deterministic(self):
        a, b = (play(load("pub_02_gale_corridor"), 120) for _ in range(2))
        self.assertEqual(a.events, b.events)

    def test_no_orders(self):
        case = load("pub_04_frontier_relay")
        case["orders"], case["hidden_orders"] = [], []
        self.assertEqual(play(case).get_score()["stats"]["crashed_drones"], 0)

    def test_one_hub_one_drone(self):
        case = load("pub_01_valley_ops")
        h = case["hubs"][0]
        case.update(hubs=[h], fleet_budget=80, default_fleet=[{"drone_class": "SCOUT", "home_hub": h["id"]}])
        case["orders"] = [o for o in case["orders"] if o["hub_id"] == h["id"]]
        self.assertGreater(play(case).get_score()["stats"]["delivered_orders"], 3)

    def test_renamed_and_mirrored_map(self):
        case = json.loads(json.dumps(load("pub_04_frontier_relay")).replace('"H1"', '"zz"').replace('"H3"', '"@7"'))
        for key in ("hubs", "orders", "hidden_orders", "storms", "no_fly_zones", "recon_zones"):
            for o in case[key]:
                o["x"] = 1000.0 - o["x"]
                if "vx" in o:
                    o["vx"] = -o["vx"]
        for w in case["wind_schedule"]:
            w["vx"] = -w["vx"]
        self.assertGreater(play(case).get_score()["total_score"], 500)

    def test_every_hub_dark(self):
        case = load("pub_03_cold_chain_surge")
        case["hub_blackouts"] = [{"id": f"B{i}", "hub_id": h["id"], "warn_tick": 25, "start_tick": 40, "end_tick": 130}
                                 for i, h in enumerate(case["hubs"])]
        self.assertEqual(play(case).get_score()["stats"]["crashed_drones"], 0)

    def test_fallback_is_valid(self):
        eng = SimulationEngine(load("pub_01_valley_ops"), record_replay=False)
        ctrl = bot.SkyFleetController(eng.get_init_config())

        def broken(st):
            raise ValueError("simulated planner bug")
        ctrl.plan = broken
        for _ in range(30):
            obs = eng.get_observation()
            acts = ctrl.decide(obs)
            _, errs = validate_tick_actions(acts, {d["id"] for d in obs["drones"]}, {h["id"] for h in obs["hubs"]},
                                            {o["id"] for o in obs["orders"]})
            self.assertEqual(errs + eng.step(acts), [])


class Sandbox(unittest.TestCase):
    def test_source_passes_security_check(self):
        self.assertEqual(validate_bot_source((ROOT / "bot.py").read_text(encoding="utf-8")), (True, []))


if __name__ == "__main__":
    unittest.main()
