"""Decode the Storm controller: rolling-horizon multi-stop tours with exact physics."""

from __future__ import annotations

import itertools
import math
import random

from skyfleet.helpers import DRONE_SPECS, NFZ_EXTRA_DRAIN, STORM_BATTERY_MULT, segment_intersects_circle

# LAM, KH, CB, PHI, MIX and the search width were compared on 60 maps (PLAN.md, "Evidence").
# The rest are reasoned defaults that were not swept individually.
P = {
    "W": 45000.0,       # typical total weighted reward, used until the map shows its own
    "LAM": 0.10,        # score points one drone-tick is worth for a 9.5-drone fleet
    "RESA": 1.0, "RESFA": 0.02,  # smaller reserve for a drone that is already in the air
    "RHOI": 0.0, "SOON": 8,  # weight of same-class drones landing at the hub within this many ticks
    "HEAD": 1.0,        # time price at tick 0 as a share of the normal price, reached at tick 30
    "LEAN": 0.3,        # how one-sided a hub's orders must be before waiting drones move to that side, 0 = never
    "SLIDE": 1,         # use leftover speed of the last flight tick to get closer to the next stop
    "RHO": 0.7, "RHOF": 0.2,  # time price of each further ready drone of a class at a hub, and its floor
    "PADQ": 1.0,        # weight of an expected queue at the charging pads
    "DARK": 0.7,        # share of the time price paid for every tick stranded at a hub without power
    "TEND": 240, "JEND": 20,  # tick when drone time is worth nothing, search rounds once no new orders can come
    "TAIL": 200,        # tick after which drone time starts losing value
    "RES": 5.0,         # battery that must remain on landing
    "RESF": 0.05,       # extra reserve per unit of planned drain
    "CB": 0.010,        # score points per battery unit (efficiency component)
    "CU": 0.00025,      # score points per unit of useful work (efficiency component)
    "SCAN": 3.0,        # expected points per hidden order revealed
    "KH": 0.5,          # discount for a Heavy on orders a smaller drone could carry
    "STICK": 0.5,       # bonus for keeping the same destination hub
    "PHI": 1.0,         # value of ending at a hub with unmet demand (lopsided maps only)
    "PHIX": 2.5,        # cap on that demand ratio
    "PHIO": 0.5,        # how much a drone of another class counts as supply
    "GATE": 0.3,        # demand imbalance at which hub positioning starts to matter
    "REPO": 0.3,        # minimum gain before an idle drone moves to another hub
    "MIXH": (0.20, 0.35, 0.45), "HPADS": 7, "HSIDE": 400, "HBUD": 980,  # mix and conditions for a HEAVY-rich fleet
    "MIX": (0.40, 0.35, 0.25),  # budget share for Scout, Runner, Heavy
    "SPEND": 4.0,       # penalty for unspent budget when choosing the fleet
    "JOINT": 1,         # 1 = fleet-wide trip queues, 0 = one trip per drone
    "JW": 2500, "JIT": 20, "JCAP": 500,  # joint search: trips tried per tick, rounds, flight checks allowed per tick
    "QUEUE": 4, "STOPS": 5,  # trips per drone and stops per trip
    "JPHI": 1.0,        # value of ending near demand in the joint plan
    "LAMC": (1.0, 1.0, 1.0),  # time price multiplier for Scout, Runner, Heavy
    "JKH": 0.15,        # discount light orders when bidding for a Heavy before pickup
    "BEAM": 8, "DEPTH": 6, "CAND": 14, "POOL": 40, "SHUF": 60,  # search width
}
PW = {"STANDARD": 1.0, "URGENT": 2.0, "CRITICAL": 4.0}
BASE = {k: v["base_drain"] for k, v in DRONE_SPECS.items()}
WORK_CAP = 400000  # flight evaluations per map before the search narrows (CPU safety, deterministic)
FAR = 999
DOCK, DROP = 24.95, 19.95  # engine radii 25 and 20, less the rounding error of observed positions


class Env:
    """Hazard and wind forecast indexed by absolute tick, with a leg cache."""

    def __init__(self, st, surge_seen):
        self.docks = [(h["x"], h["y"]) for h in st["hubs"]]
        self.t0 = self.now = t = st["tick"]
        self.end = t + 110
        ws = [(t, st["wind"]["vx"], st["wind"]["vy"])] + [(w["tick"], w["vx"], w["vy"]) for w in st["wind_forecast"]]
        self.work = 0
        self.wx, self.wy, self.chg = {}, {}, {}
        for i, (a, vx, vy) in enumerate(ws):
            b = ws[i + 1][0] if i + 1 < len(ws) else self.end + 1
            for k in range(a, b):
                self.wx[k], self.wy[k], self.chg[k] = 0.35 * vx, 0.35 * vy, b
        self.wmax = max(math.hypot(0.35 * w[1], 0.35 * w[2]) for w in ws)
        self.storms = []
        for s in st["storms"]:
            x, y, vx, vy, r, base = s["x"], s["y"], s["vx"], s["vy"], s["radius"], s["base_radius"]
            tgt = max(r, s["target_radius"])
            start = surge_seen.get(s["id"], t)
            tr = {}
            for k in range(t, self.end + 1):
                if k > t:
                    x += vx + 0.15 * self.wx[k] / 0.35
                    y += vy + 0.15 * self.wy[k] / 0.35
                    if x < 0:
                        x, vx = -x, abs(vx)
                    elif x > 1000:
                        x, vx = 2000 - x, -abs(vx)
                    if y < 0:
                        y, vy = -y, abs(vy)
                    elif y > 1000:
                        y, vy = 2000 - y, -abs(vy)
                    if s["surge_status"] == "CALM":
                        r = base
                    else:
                        r = base + (tgt - base) * min(1.0, max(0.0, (k - start) / 5.0))
                tr[k] = (x, y, r)
            self.storms.append(tr)
        self.nfz = [(z["x"], z["y"], z["radius"], z["start_tick"], z["end_tick"]) for z in st["no_fly_zones"]]
        self.sig = self.signature(st)
        self.cache = {}

    @staticmethod
    def signature(st):
        return (tuple(z["id"] for z in st["no_fly_zones"]), tuple(s["surge_status"] for s in st["storms"]),
                st["wind_forecast"][-1]["tick"] if st["wind_forecast"] else -1)

    def valid(self, st):
        if self.sig[:2] != self.signature(st)[:2] or st["tick"] > self.t0 + 30:
            return False
        for w in st["wind_forecast"]:
            if self.wx.get(w["tick"], 1e9) != 0.35 * w["vx"] or self.wy.get(w["tick"], 1e9) != 0.35 * w["vy"]:
                return False
        for s, tr in zip(st["storms"], self.storms):
            x, y, r = tr[st["tick"]]
            if abs(x - s["x"]) + abs(y - s["y"]) > 0.5 or abs(r - s["radius"]) > 1.0:
                return False
        return True

    def in_storm(self, x, y, t):
        for tr in self.storms:
            sx, sy, r = tr[t]
            if (x - sx) ** 2 + (y - sy) ** 2 <= r * r:
                return True
        return False

    def in_nfz(self, x, y, t):
        for zx, zy, r, a, b in self.nfz:
            if a <= t <= b and (x - zx) ** 2 + (y - zy) ** 2 <= r * r:
                return True
        return False

    def delivery_drain(self, x, y, t):
        """DELIVER is a separate tick. Charging pads and power status do not affect docking."""
        for hx, hy in self.docks:
            if math.hypot(hx - x, hy - y) <= DOCK:
                return 0.0
        if t > self.end:
            return math.inf
        drain = 0.3 * (STORM_BATTERY_MULT if self.in_storm(x, y, t) else 1.0)
        return drain + NFZ_EXTRA_DRAIN if self.in_nfz(x, y, t) else drain

    def crosses(self, x, y, ax, ay, t):
        for tr in self.storms:
            sx, sy, r = tr[t]
            if segment_intersects_circle(x, y, ax, ay, sx, sy, r + 0.1):
                return True
        for zx, zy, r, a, b in self.nfz:
            if a <= t <= b and segment_intersects_circle(x, y, ax, ay, zx, zy, r + 0.1):
                return True
        return False

    def slide(self, sp, x, y, tx, ty, R, t, nxt):
        """Arriving this tick: use the leftover speed to end the tick inside the circle but closer to the next stop."""
        s = sp * (0.55 if self.in_storm(x, y, t) else 1.0) * (0.5 if self.in_nfz(x, y, t) else 1.0) - 0.05
        wx, wy = self.wx[t], self.wy[t]
        q = math.hypot(nxt[0] - tx, nxt[1] - ty)
        f = min(1.0, (R - 0.5) / q) if q > 1.0 else 0.0
        gx, gy = tx + (nxt[0] - tx) * f, ty + (nxt[1] - ty) * f  # best parking point
        ex, ey = self.step(sp, x, y, tx, ty, R, t)[2:4]
        for i in range(8, 0, -1):
            ax, ay = ex + (gx - ex) * i / 8.0, ey + (gy - ey) * i / 8.0
            bx, by = ax - wx, ay - wy
            if math.hypot(bx - x, by - y) <= s and min(ax, ay, bx, by) >= 0.0 and max(ax, ay, bx, by) <= 1000.0 \
                    and math.hypot(ax - tx, ay - ty) <= R and not self.crosses(x, y, ax, ay, t) \
                    and not self.in_nfz(ax, ay, t + 1):
                return bx, by
        return None

    def step(self, sp, x, y, tx, ty, R, t):
        """One engine-exact MOVE towards the disc (tx, ty, R): command, endpoint, distance."""
        s = sp
        if self.in_storm(x, y, t):
            s *= 0.55
        if self.in_nfz(x, y, t):
            s *= 0.5
        wx, wy = self.wx[t], self.wy[t]
        dx, dy = tx - x, ty - y
        d = math.hypot(dx, dy) or 1e-9
        ux, uy = dx / d, dy / d
        a = wx * ux + wy * uy
        c = wy * ux - wx * uy
        g = a + math.sqrt(max(0.0, s * s - c * c))
        go = min(d - (R - 0.3), g)
        cx, cy = x + ux * go - wx, y + uy * go - wy
        cx, cy = min(1000.0, max(0.0, cx)), min(1000.0, max(0.0, cy))
        vx, vy = cx - x, cy - y
        v = math.hypot(vx, vy)
        if v > s:
            vx, vy = vx * s / v, vy * s / v
        nx, ny = min(1000.0, max(0.0, x + vx + wx)), min(1000.0, max(0.0, y + vy + wy))
        return cx, cy, nx, ny, math.hypot(nx - x, ny - y)

    def sim(self, sp, base, x, y, tx, ty, R, t):
        """Fly straight; returns (n, x, y, A, B, nfz_hits, None, first_obstacle). Inlined step()."""
        n, A, B, nf, hit = 0, 0.0, 0.0, 0, None
        hyp, WX, WY, storms, end = math.hypot, self.wx, self.wy, self.storms, self.end
        zones = [z for z in self.nfz if z[4] >= t and z[3] <= t + 70]
        while True:
            dx, dy = tx - x, ty - y
            d = hyp(dx, dy)
            if d <= R:
                return (n, round(x, 3), round(y, 3), A, B, nf, None, hit)
            if n >= 70 or t >= end:
                return (FAR, x, y, 1e6, 0.0, 0, None, hit)
            s = sp
            near = []
            slack = 1e9
            for tr in storms:
                sx, sy, r = tr[t]
                q = hyp(x - sx, y - sy)
                if q - r < slack:
                    slack = q - r
                if q <= r:
                    s = 0.55 * sp
                if q <= r + 60.0:
                    near.append((sx, sy, r))
            act = []
            for z in zones:
                q = hyp(x - z[0], y - z[1]) - z[2]
                if q < slack:
                    slack = q
                if z[3] <= t <= z[4]:
                    q = hyp(x - z[0], y - z[1])
                    if q <= z[2] + 60.0:
                        act.append(z)
                        if q <= z[2]:
                            s *= 0.5
                            break
            wx, wy = WX[t], WY[t]
            ux, uy = dx / d, dy / d
            c = wy * ux - wx * uy
            g = s * s - c * c
            g = wx * ux + wy * uy + (math.sqrt(g) if g > 0 else 0.0)
            go = d - R + 0.3
            if slack > 100.0 and go > 2.0 * g and g > 1.0:  # nothing near: jump several ticks
                k = min(int(go / g), self.chg[t] - t, int((slack - 10.0) / (g + 13.0)), end - t)
                if k > 1:
                    nx, ny = x + ux * g * k, y + uy * g * k
                    if 20.0 < nx < 980.0 and 20.0 < ny < 980.0 and 20.0 < x < 980.0 and 20.0 < y < 980.0:
                        A += k * (base + 0.035 * g)
                        B += 0.12 * k
                        x, y, t, n = nx, ny, t + k, n + k
                        continue
            if go > g:
                go = g
            cx, cy = x + ux * go - wx, y + uy * go - wy
            if cx < 0.0 or cy < 0.0 or cx > 1000.0 or cy > 1000.0 or go < 1.0:
                _, _, nx, ny, go = self.step(sp, x, y, tx, ty, R, t)
            else:
                nx, ny = x + ux * go, y + uy * go
                if nx < 0.0 or ny < 0.0 or nx > 1000.0 or ny > 1000.0:
                    _, _, nx, ny, go = self.step(sp, x, y, tx, ty, R, t)
            m = 1.0
            mx, my = nx - x, ny - y
            mm = mx * mx + my * my or 1e-12
            for sx, sy, r in near:
                q = ((sx - x) * mx + (sy - y) * my) / mm
                q = 0.0 if q < 0.0 else (1.0 if q > 1.0 else q)
                if (sx - x - q * mx) ** 2 + (sy - y - q * my) ** 2 <= (r + 0.05) ** 2:
                    m = 2.4
                    hit = hit or (sx, sy, r)
                    break
            A += (base + 0.035 * go) * m
            B += 0.12 * m
            for z in act:
                if segment_intersects_circle(x, y, nx, ny, z[0], z[1], z[2] + 0.05):
                    A += 6.0
                    nf += 1
                    if nf == 1:
                        hit = z[:3]
                    break
            x, y, t, n = nx, ny, t + 1, n + 1

    def leg(self, sp, base, x, y, tx, ty, R, t, depth=1):
        ahead = t - self.now
        if ahead > 6 and not self.nfz:  # closure boundaries require the exact departure tick
            t -= t % (2 if ahead <= 14 else 4)
        key = (sp, x, y, tx, ty, R, t)
        got = self.cache.get(key)
        if got is None:
            self.work += 1
            got = self.cache[key] = self._leg(sp, base, x, y, tx, ty, R, t, depth)
        return got

    def _leg(self, sp, base, x, y, tx, ty, R, t, depth):
        dx, dy = tx - x, ty - y
        d = math.hypot(dx, dy)
        if d <= R:
            return (0, x, y, 0.0, 0.0, 0, None)
        if t >= self.end - 2:
            return (FAR, x, y, 1e6, 0.0, 0, None)
        ux, uy = dx / d, dy / d
        wx, wy = self.wx[t], self.wy[t]
        c = wy * ux - wx * uy
        g = wx * ux + wy * uy + math.sqrt(max(0.0, sp * sp - c * c))
        go = d - (R - 0.3)
        n = max(1, math.ceil(go / g - 1e-9)) if g > 1 else FAR
        if t + n >= self.end:
            return (FAR, x, y, 1e6, 0.0, 0, None)
        ex, ey = x + ux * go, y + uy * go
        if t + n <= self.chg[t]:
            clear = True
            gx, gy = ux * g, uy * g
            for tr in self.storms:
                sx, sy, r = tr[t + n // 2]
                if not segment_intersects_circle(x, y, ex, ey, sx, sy, max(r, tr[t][2], tr[t + n][2]) + 5 + 3.5 * n):
                    continue
                g2 = g * g
                for k in range(n):  # exact per-tick test, cheap because the flight is a straight line
                    sx, sy, r = tr[t + k]
                    fx, fy = sx - x - gx * k, sy - y - gy * k
                    q = (fx * gx + fy * gy) / g2
                    m = 1.0 if k < n - 1 else (go - g * k) / g
                    q = 0.0 if q < 0 else (m if q > m else q)
                    fx, fy = fx - gx * q, fy - gy * q
                    if fx * fx + fy * fy <= (r + 0.1) ** 2:
                        clear = False
                        break
                if not clear:
                    break
            if clear:
                for zx, zy, r, a, b in self.nfz:
                    if a < t + n and b >= t and segment_intersects_circle(x, y, ex, ey, zx, zy, r + 0.5):
                        clear = False
                        break
            if clear:
                return (n, round(ex, 3), round(ey, 3), n * base + 0.035 * go, 0.12 * n, 0, None)
        best = self.sim(sp, base, x, y, tx, ty, R, t)
        hit = best[7]
        best = best[:7]
        if hit is None or depth <= 0 or (best[5] == 0 and t - self.now > 12):
            return best

        def cost(L):
            return L[0] + (L[3] + 3 * L[4]) / 9.0 + 25 * L[5]

        bc = cost(best)
        hx, hy, r = hit
        # Waypoint beside the obstacle. Clipping a storm edge can be cheaper than a full detour,
        # so wider waypoints are tried only while the best path still touches a no-fly zone.
        for off in (r + 10.0, r + 35.0):
            if off > r + 10.0 and best[5] == 0:
                break
            side = 1 if (x - hx) * -uy + (y - hy) * ux >= 0 else -1  # the side the straight line already passes on
            for sg in (side, -side):
                if sg != side and best[5] == 0 and best[6]:
                    break
                px, py = hx - uy * sg * off, hy + ux * sg * off
                px, py = min(995.0, max(5.0, px)), min(995.0, max(5.0, py))
                if math.hypot(px - x, py - y) < 6.0:
                    continue
                a = self.sim(sp, base, x, y, px, py, 6.0, t)
                if a[0] >= FAR or a[0] + a[3] / 9 + 25 * a[5] >= bc:
                    continue
                b = self.leg(sp, base, a[1], a[2], tx, ty, R, t + a[0], depth - 1)
                L = (a[0] + b[0], b[1], b[2], a[3] + b[3], a[4] + b[4], a[5] + b[5], (px, py))
                if cost(L) < bc - 1e-9:
                    best, bc = L, cost(L)
        return best

    def command(self, sp, base, x, y, tx, ty, R, t, keep=None):
        """Next MOVE target, plus the waypoint in use. keep = waypoint chosen on an earlier tick."""
        L = self.leg(sp, base, x, y, tx, ty, R, t)
        wp = L[6]
        if keep and keep != wp and math.hypot(keep[0] - x, keep[1] - y) > 6.0:
            a = self.sim(sp, base, x, y, keep[0], keep[1], 6.0, t)
            if a[0] < FAR:
                b = self.leg(sp, base, a[1], a[2], tx, ty, R, t + a[0])
                # A remembered waypoint must not undo a new closure warning.
                if (a[5] + b[5] <= L[5]
                        and a[0] + b[0] + (a[3] + b[3]) / 9.0 + 25 * (a[5] + b[5])
                        < L[0] + L[3] / 9.0 + 25 * L[5] - 1e-9):
                    wp = keep
        if wp:
            tx, ty, R = wp[0], wp[1], 6.0
        cx, cy = self.step(sp, x, y, tx, ty, R, t)[:2]
        return cx, cy, wp


class SkyFleetController:
    def __init__(self, config: dict) -> None:
        self.hubs = [dict(h) for h in config["hubs"]]
        self.hid = {h["id"]: i for i, h in enumerate(self.hubs)}
        self.spec = config["drone_specs"]
        self.T = int(config["max_ticks"])
        self.zones = {z["id"]: dict(z) for z in config.get("initial_recon_zones", [])}
        self.env = None
        self.surge_seen = {}
        self.goal = {}
        self.dest = {}      # drone -> hub where it will next be free
        self.seen = set()
        self.way = {}       # drone -> (target, detour waypoint in use)
        self.dem = [2.0] * len(self.hubs)
        self.rng = random.Random(7)
        self.jplan, self.memo, self.jenv, self.bkey, self.jwork, self.errors = {}, {}, None, None, 0, []
        self.lean = [[0.0, 0.0, 1e-9] for _ in self.hubs]  # value-weighted direction of each hub's orders
        self.disc = {}      # drone -> share of the time price it pays
        self.jsig = self.jold = self.black = self.busy = None
        self.spent = 0      # flight evaluations used so far
        self.W, self.spawned = P["W"], 0.0
        self.n0 = max(1, len(config["drones"]))
        self.price()

    def price(self):
        """Cumulative value of drone time by tick."""
        # Cap time pressure for tiny fleets so a single drone can still accept a short trip.
        lam = self.lam = P["LAM"] * 9.5 / max(3, self.n0)
        self.L = [0.0]
        for k in range(self.T + 130):
            f = min(1.0, P["HEAD"] + (1.0 - P["HEAD"]) * k / 30.0) if k < P["TAIL"] else max(0.0, (P["TEND"] - k) / max(1, P["TEND"] - P["TAIL"]))
            self.L.append(self.L[-1] + lam * f)

    # ---------------------------------------------------------------- draft
    @staticmethod
    def heavy_country(config):
        """Do conditions suit heavy lifters? The cargo is unknown at tick 0, but what a HEAVY needs is not: pads for its
        long recharges, short hauls for its low speed, and a budget that still leaves enough fast drones."""
        xs, ys = [h["x"] for h in config["hubs"]], [h["y"] for h in config["hubs"]]
        side = max(min(xs), 1000.0 - max(xs), min(ys), 1000.0 - max(ys))  # widest strip without a hub: long hauls
        return (sum(h["charge_pads"] for h in config["hubs"]) >= P["HPADS"] and side <= P["HSIDE"]
                and config["fleet_budget"] >= P["HBUD"])

    def select_fleet(self, config: dict) -> list[dict] | None:
        budget, cap = int(config["fleet_budget"]), int(config["max_fleet_size"])
        cost = {k: int(v["cost"]) for k, v in config["drone_specs"].items()}
        hubs = [h["id"] for h in config["hubs"]]
        mix = P["MIXH"] if self.heavy_country(config) else P["MIX"]
        best = None
        for h in range(0, cap + 1):
            for r in range(0, cap + 1 - h):
                left = budget - h * cost["HEAVY"] - r * cost["RUNNER"]
                if left < 0:
                    break
                s = min(cap - h - r, left // cost["SCOUT"])
                n = s + r + h
                if n < 1:
                    continue
                used = s * cost["SCOUT"] + r * cost["RUNNER"] + h * cost["HEAVY"]
                dev = (abs(s * cost["SCOUT"] / budget - mix[0]) + abs(r * cost["RUNNER"] / budget - mix[1])
                       + abs(h * cost["HEAVY"] / budget - mix[2]) + P["SPEND"] * (budget - used) / budget)
                key = (round(dev, 6), -n, s, r, h)
                if best is None or key < best:
                    best = key
        if best is None:
            return None
        _, _, s, r, h = best
        out, i = [], 0
        for cls, k in (("HEAVY", h), ("RUNNER", r), ("SCOUT", s)):
            for _ in range(k):
                out.append({"drone_class": cls, "home_hub": hubs[i % len(hubs)]})
                i += 1
        return out

    # ---------------------------------------------------------------- value
    def points(self, o, td, tl):
        """Score points for delivering order o at tick td when loaded at tl."""
        if td > o["expire_tick"] or td >= self.T:
            return 0.0
        v = o["_v"]
        if o["perishable"]:
            f = o["first_loaded_tick"]
            v *= max(0.35, 1.0 - o["decay_rate"] * (td - (tl if f is None else f)))
        dl = o["deadline_tick"]
        if td <= dl:
            k = 700.0
            if o["priority"] != "STANDARD":
                k += 60.0 * (dl - td) / max(1, dl - o["spawn_tick"])
        else:
            k = 225.0
        return v * k / self.W + o["_u"]

    # ---------------------------------------------------------------- tours
    def search(self, d, x, y, ts, batt, cap, cargo, cands, hub, now):
        """Beam search over delivery sequences.

        ts is the tick at which the drone is ready at (x, y). With a hub, one LOAD at ts
        picks up every chosen candidate. Returns (value, mask, loads, seq, end_hub, precharge).
        """
        env, sp, base, maxp = self.env, d["max_speed"], BASE[d["drone_class"]], d["max_payload"]
        W0 = sum(o["weight"] for o in cargo)
        small = self.spec["RUNNER"]["max_payload"] if d["drone_class"] == "HEAVY" else 0.0
        items = [(o, False) for o in cargo] + [(o, True) for o in cands]
        Lc, lam_b = self.L, self.lam / 9.0 + P["CB"]
        l0 = Lc[min(now, self.T)]
        load = 1 if hub is not None else 0
        out = []
        vmax = sp + env.wmax
        phi = self.phi(d)

        def finish(node):
            t, nx, ny, pts, D, SB, seq, mask, loads, _, rem, scanned, cp, _, _, Dt, need1 = node
            if load and not loads and not scanned:
                return None
            best = None
            near = sorted((math.hypot(nx - h["x"], ny - h["y"]), hi) for hi, h in enumerate(self.hubs))[:2]
            if len(near) > 1 and near[1][0] > 1.6 * near[0][0] + 60.0:
                near.pop()
            for _, hi in near:
                h = self.hubs[hi]
                L = env.leg(sp, base, nx, ny, h["x"], h["y"], DOCK, t)
                if L[0] >= FAR or L[5]:
                    continue
                dr = L[3] + L[4] * rem
                D2 = D + dr
                if cp - D2 < P["RES"] + P["RESF"] * D2:
                    continue
                v = (pts - (Lc[min(t + L[0], self.T)] - l0) - lam_b * (Dt + dr)
                     + phi[hi] * min(1.0, max(0.0, (self.T - 30 - t - L[0]) / 40.0)))
                if best is None or v > best[0]:
                    best = (v, hi, D2, t + L[0])
            left = self.T - t
            if left < 45 and not any(a < self.T and t <= b and math.hypot(nx - zx, ny - zy) <= r + 0.1
                                     for zx, zy, r, a, b in env.nfz):
                D2 = D + (0.6 * 2.4 + 0.1) * left
                if cp - D2 > 2.0:
                    v = pts - (Lc[self.T] - l0) - P["CB"] * Dt
                    if best is None or v > best[0]:
                        best = (v, -1, D2 - P["RES"], self.T)
            if best is None:
                return None
            v, hi, D2, te = best
            need = need1 if need1 else D2 * (1 + P["RESF"]) + P["RES"]
            k = math.ceil((need - batt) / 9.0) if need > batt else 0
            return (v, mask, loads, seq, hi, k, te, max(1.0, cp - D2))

        # node: tick, x, y, points, drain and weight-ticks since last charge, sequence, mask, loads,
        # total weight taken, cargo not yet dropped, scanned, battery at last charge,
        # spare battery and weight-ticks before the recharge stop, total drain, battery needed at start
        beam = [(ts + load, x, y, 0.0, 0.0, 0.0, (), 0, (), W0, W0, False, cap, 0.0, 0.0, 0.0, 0.0)]
        beam_n = P["BEAM"] if self.spent + env.work < WORK_CAP else 2
        for depth in range(P["DEPTH"]):
            kids = []
            for node in beam:
                t, nx, ny, pts, D, SB, seq, mask, loads, W, rem, scanned, cp, s1, SB1, Dt, need1 = node
                for o, new in items:
                    if mask & o["_m"]:
                        continue
                    w = o["weight"]
                    if new and W + w > maxp + 1e-6:
                        continue
                    if o["_scan"]:
                        L = env.leg(sp, base, nx, ny, o["x"], o["y"], d["sensor_radius"] - 2.0, t)
                        ta = t + L[0]
                        if L[0] >= FAR or L[5] or ta < o["active_tick"] or ta > o["expire_tick"]:
                            continue
                        dr = L[3] + L[4] * rem
                        if D + dr + P["RES"] <= cp:
                            kids.append((ta, L[1], L[2], pts + o["_v"], D + dr, SB + L[4],
                                         seq + (o["id"],), mask | o["_m"], loads, W, rem, True, cp, s1, SB1,
                                         Dt + dr, need1))
                        continue
                    ox, oy = o["x"], o["y"]
                    dist = math.hypot(ox - nx, oy - ny)
                    lb = (dist - 20.0) / vmax
                    if t + lb > o["expire_tick"] or t + lb >= self.T:
                        continue
                    if lb > 9 and pts and self.points(o, t + math.ceil(lb), ts) < self.lam * lb:
                        continue
                    if new:
                        r2, W2, l2, car, add = rem, W + w, loads + (o["id"],), w + rem, w
                    else:
                        r2, W2, l2, car, add = rem - w, W, loads, rem, 0.0
                    if s1 - add * SB1 < 0 and need1:
                        continue
                    L = env.leg(sp, base, nx, ny, ox, oy, DROP, t)
                    td = t + L[0]
                    p = self.points(o, td, ts) if L[0] < FAR else 0.0
                    if new and w <= small:
                        p *= 1.0 - P["KH"]
                    if p > 0 and not L[5]:
                        delivery = env.delivery_drain(L[1], L[2], td)
                        dr = add * SB + L[3] + L[4] * car + delivery
                        c2 = cp - add * SB1
                        if delivery < NFZ_EXTRA_DRAIN and D + dr + P["RES"] <= c2:
                            kids.append((td + 1, L[1], L[2], pts + p, D + dr, SB + L[4],
                                         seq + (o["id"],), mask | o["_m"], l2, W2, r2, scanned, c2,
                                         s1 - add * SB1, SB1, Dt + dr + add * SB1,
                                         need1 + add * SB1 if need1 else 0.0))
                    if need1 or dist < 330.0:
                        continue
                    # one recharge stop on the way
                    for hi, h in enumerate(self.hubs):
                        a, b = math.hypot(h["x"] - nx, h["y"] - ny), math.hypot(h["x"] - ox, h["y"] - oy)
                        if a < 60.0 or b >= dist or a + b > 1.4 * dist + 40.0:
                            continue
                        A = env.leg(sp, base, nx, ny, h["x"], h["y"], DOCK, t)
                        if A[0] >= FAR or A[5]:
                            continue
                        d1 = D + add * SB + A[3] + A[4] * car
                        spare = cp - d1 - P["RES"] - P["RESF"] * d1
                        if spare < 0:
                            continue
                        arr, ta = cp - d1, t + A[0]
                        back = min(math.hypot(q["x"] - ox, q["y"] - oy) for q in self.hubs)
                        want = 1.12 * ((base + 0.12 * car) * b / sp + 0.035 * b + base * back / sp
                                       + 0.035 * back) + P["RES"] + 5.0
                        want = min(want, d["max_battery"])
                        wait = max(0, math.ceil((want - arr) / 9.0))
                        hs = self.hstate[hi]
                        if wait and hs["blackout_end"] is not None and ta + wait > self.now + (hs["blackout_in"] or 0) \
                                and ta <= hs["blackout_end"]:
                            continue
                        c2 = min(d["max_battery"], arr + 9.0 * wait)
                        B = env.leg(sp, base, A[1], A[2], ox, oy, DROP, ta + wait)
                        td = ta + wait + B[0]
                        p = self.points(o, td, ts) if B[0] < FAR else 0.0
                        if new and w <= small:
                            p *= 1.0 - P["KH"]
                        delivery = env.delivery_drain(B[1], B[2], td)
                        db = B[3] + B[4] * car + delivery
                        if p <= 0 or B[5] or delivery >= NFZ_EXTRA_DRAIN or db + P["RES"] > c2:
                            continue
                        kids.append((td + 1, B[1], B[2], pts + p, db, B[4],
                                     seq + (f"@{hi}", o["id"]), mask | o["_m"], l2, W2, r2, scanned, c2, spare,
                                     SB + A[4], Dt + d1 - D + db, d1 * (1 + P["RESF"]) + P["RES"]))
            if not kids:
                break
            rank = [(q[3] - (Lc[min(q[0], self.T)] - l0) - lam_b * q[15], q) for q in kids]
            rank.sort(key=lambda q: (-q[0], q[1][6]))
            seen, nxt = set(), []
            for _, kid in rank[: beam_n * 3]:
                sig = (kid[7], kid[6][-1])
                if sig in seen:
                    continue
                f = finish(kid)
                if f:
                    seen.add(sig)
                    out.append(f)
                    nxt.append((f[0], kid))
            nxt.sort(key=lambda q: (-q[0], q[1][6]))
            beam = [k for _, k in nxt[: beam_n]]
            if not beam:
                break
        out.sort(key=lambda q: (-q[0], q[3]))
        uniq, res = set(), []
        for q in out:  # best route per set of orders
            if q[1] not in uniq:
                uniq.add(q[1])
                res.append(q)
        return res

    # ---------------------------------------------------------------- tick
    def decide(self, st: dict) -> list[dict]:
        try:
            return self.plan(st)
        except Exception as exc:  # an escaped error would zero the whole map
            self.errors.append(f"t{st['tick']} {type(exc).__name__}: {exc}")
            self.env = None
            return self.fallback(st)

    def fallback(self, st):
        """Plain rules without forecasts: deliver in range, charge at a hub, otherwise fly to the nearest hub."""
        acts, orders = [], {o["id"]: o for o in st["orders"]}
        for d in st["drones"]:
            if d["crashed"]:
                continue
            did, x, y = d["id"], d["x"], d["y"]
            near = [c for c in d["cargo"] if c in orders and math.hypot(orders[c]["x"] - x, orders[c]["y"] - y) <= DROP]
            h = min(self.hubs, key=lambda q: (math.hypot(q["x"] - x, q["y"] - y), q["id"]))
            if near:
                acts.append({"type": "DELIVER", "drone_id": did, "order_id": near[0], "debug_label": "fallback"})
            elif math.hypot(h["x"] - x, h["y"] - y) <= DOCK:
                acts.append({"type": "CHARGE", "drone_id": did, "hub_id": h["id"], "debug_label": "fallback"})
            else:
                acts.append({"type": "MOVE", "drone_id": did, "x": h["x"], "y": h["y"], "debug_label": "fallback"})
        return acts

    def plan(self, st):
        now = st["tick"]
        for s in st["storms"]:
            if s["surge_status"] == "WARNING":
                self.surge_seen.setdefault(s["id"], now + 10)
            elif s["surge_status"] == "CALM":
                self.surge_seen.pop(s["id"], None)
            else:
                self.surge_seen.setdefault(s["id"], now)
        if self.env is None or not self.env.valid(st):
            if self.env is not None:
                self.spent += self.env.work
            self.env = Env(st, self.surge_seen)
        env = self.env
        env.now = now
        hubs = self.hstate = st["hubs"]
        self.now = now

        orders, bit = {}, 1
        for o in st["orders"]:
            o["_v"] = o["base_reward"] * PW[o["priority"]]
            h = self.hubs[self.hid[o["origin_hub_id"]]]
            o["_u"] = P["CU"] * (o["weight"] + 2.0) * math.hypot(o["x"] - h["x"], o["y"] - h["y"])
            o["_m"], o["_scan"] = bit, False
            bit <<= 1
            orders[o["id"]] = o
            if o["id"] not in self.seen:
                self.seen.add(o["id"])
                self.dem[self.hid[o["origin_hub_id"]]] += o["_v"] / 270.0
                q, r = self.lean[self.hid[o["origin_hub_id"]]], math.hypot(o["x"] - h["x"], o["y"] - h["y"]) or 1.0
                q[0] += o["_v"] * (o["x"] - h["x"]) / r
                q[1] += o["_v"] * (o["y"] - h["y"]) / r
                q[2] += o["_v"]
                self.spawned += o["_v"]
        # Total reward estimate: what has spawned so far, extrapolated and blended with a prior.
        hidden = 400.0 * sum(z["hidden_order_count"] for z in self.zones.values()) * max(0.0, 1.0 - now / 60.0)
        self.W2 = (self.spawned + hidden + 0.35 * P["W"]) / (min(1.0, (now + 1) / 205.0) + 0.35)
        if not P["JOINT"]:
            self.W = self.W2
        live = {z["id"] for z in st["recon_zones"]}
        scans = []
        for zid, z in sorted(self.zones.items()):
            if z["expire_tick"] < now or (z["active_tick"] <= now and zid not in live):
                continue
            z.update(_v=P["SCAN"] * z["hidden_order_count"], _m=bit, _scan=True, weight=0.0)
            bit <<= 1
            if now >= z["active_tick"] - 25:
                scans.append(z)
        at = [[] for _ in self.hubs]
        for o in st["orders"]:
            if o["status"] == "AVAILABLE":
                at[self.hid[o["hub_id"]]].append(o)

        acts, pools, info = {}, {}, {}
        used, busy = 0, []
        drones = [d for d in st["drones"] if not d["crashed"]]
        for d in drones:
            dock = None
            for i, h in enumerate(self.hubs):
                if math.hypot(d["x"] - h["x"], d["y"] - h["y"]) <= DOCK:
                    dock = i
                    break
            info[d["id"]] = dock
            if dock is not None and not d["cargo"]:
                self.dest[d["id"]] = dock
        self.fleet = [(d["id"], d["drone_class"], self.dest.get(d["id"])) for d in drones]
        if P["JOINT"]:
            return self.joint(drones, info, orders, scans, hubs, now)
        for d in drones:  # loaded drones first
            if not d["cargo"]:
                continue
            dock = info[d["id"]]
            cargo = [orders[c] for c in d["cargo"] if c in orders]
            free = [z for z in scans if not used & z["_m"]]
            cap = self.cap(d, hubs[dock]) if dock is not None else d["battery"]
            plans = self.search(d, d["x"], d["y"], now, d["battery"], cap, cargo, free, None, now)
            if dock is not None:
                c2 = self.shortlist(d, at[dock], dock, now, used) + free
                plans = self.shift(d, plans, dock, now, orders)
                plans += self.shift(d, self.search(d, d["x"], d["y"], now, d["battery"], cap, cargo, c2, dock, now),
                                    dock, now, orders)
                plans.sort(key=lambda q: (-q[0], q[3]))
            if plans:
                used |= plans[0][1]
                self.dest[d["id"]] = plans[0][4]
                acts[d["id"]] = self.act(d, dock, dock, plans[0], orders, hubs, now)
                if plans[0][4] >= 0:
                    busy.append((d, plans[0]))
            else:
                acts[d["id"]] = self.rescue(d, dock, hubs, now, cargo)
        self.fleet = [(d["id"], d["drone_class"], self.dest.get(d["id"])) for d in drones]
        for d in drones:
            if d["cargo"]:
                continue
            pools[d["id"]] = self.options(d, info[d["id"]], at, scans, hubs, orders, now, used)
        real = set(pools)
        for d, p in busy:
            if p[6] < self.T - 15:
                h = self.hubs[p[4]]
                c = self.shortlist(d, at[p[4]], p[4], p[6], used)
                if c:
                    ps = self.search(d, h["x"], h["y"], p[6], p[7], d["max_battery"], [], c, p[4], p[6])
                    pools[d["id"]] = [(q[0], p[4], q) for q in self.shift(d, ps, p[4], p[6], orders)
                                      if q[0] > 0][: P["POOL"]]
        pick = self.assign([d for d in drones if d["id"] in pools], pools)
        pools = {k: v for k, v in pools.items() if k in real}
        for v in pick.values():
            used |= v[2][1]
        for d in drones:  # every stored plan was taken by others: search what is left
            if d["id"] in pools and d["id"] not in pick and pools[d["id"]]:
                more = self.options(d, info[d["id"]], at, scans, hubs, orders, now, used)
                if more:
                    pick[d["id"]] = more[0]
                    used |= more[0][2][1]
        for d in drones:
            if d["id"] not in pools:
                continue
            p = pick.get(d["id"])
            if p is not None:
                self.dest[d["id"]] = p[2][4]
        self.fleet = [(d["id"], d["drone_class"], self.dest.get(d["id"])) for d in drones]
        for d in drones:
            if d["id"] not in pools:
                continue
            dock, p = info[d["id"]], pick.get(d["id"])
            if p is None:
                acts[d["id"]] = self.rest(d, dock, hubs, now)
            else:
                self.goal[d["id"]] = p[1] if p[2][2] or p[1] != dock else -1
                acts[d["id"]] = self.act(d, dock, p[1], p[2], orders, hubs, now)
        return [acts[d["id"]] for d in drones]

    def cap(self, d, h):
        if h["power_status"] == "OUTAGE":
            return d["battery"]
        if h["power_status"] == "WARNING":
            return min(d["max_battery"], d["battery"] + 9.0 * h["blackout_in"])
        return d["max_battery"]

    def phi(self, d):
        """Per-hub value of being free there: demand share against drones already heading there."""
        nh = len(self.hubs)
        sup = [0.0] * nh
        for i, c, h in self.fleet:
            if i != d["id"] and h is not None and h >= 0:
                sup[h] += 1.0 if c == d["drone_class"] else P["PHIO"]
        tot, n = sum(self.dem), sum(sup) + 1.0
        lop = 1.0 - min(self.dem) * nh / tot
        gate = min(1.0, max(0.0, (lop - P["GATE"]) / 0.25))
        self.gate = gate
        return [gate * P["PHI"] * min(P["PHIX"], self.dem[h] / tot * n / (sup[h] + 1.0)) for h in range(nh)]

    def shortlist(self, d, orders, hi, ts, used):
        h, sp, rows = self.hubs[hi], d["max_speed"], []
        for o in orders:
            if used & o["_m"] or o["weight"] > d["max_payload"]:
                continue
            n = max(0.0, math.hypot(o["x"] - h["x"], o["y"] - h["y"]) - 20.0) / sp
            p = self.points(o, ts + 1 + math.ceil(n), ts)
            if p > 0:
                rows.append((-p / (n + 3.0), o["id"], o))
        rows.sort(key=lambda q: q[:2])
        return [r[2] for r in rows[: P["CAND"] if self.spent + self.env.work < WORK_CAP else 5]]

    def options(self, d, dock, at, scans, hubs, orders, now, used):
        """All (value, hub, plan) choices of an empty drone, best first."""
        env, sp, base = self.env, d["max_speed"], BASE[d["drone_class"]]
        out = []
        free = [z for z in scans if not used & z["_m"]]
        if dock is None and free:  # already flying: a scan needs no hub first
            for p in self.search(d, d["x"], d["y"], now, d["battery"], d["battery"], [], free, None, now):
                out.append((p[0] + (P["STICK"] if self.goal.get(d["id"]) == -1 else 0.0), -1, p))
        for hi, h in enumerate(self.hubs):
            if hi == dock:
                n, drain, x, y = 0, 0.0, d["x"], d["y"]
            else:
                L = env.leg(sp, base, d["x"], d["y"], h["x"], h["y"], DOCK, now)
                if L[0] >= FAR or L[5] or d["battery"] - L[3] < 1.5:
                    continue
                n, drain, x, y = L[0], L[3], L[1], L[2]
            ts, b = now + n, d["battery"] - drain
            hs = hubs[hi]
            if hs["blackout_end"] is not None and ts <= hs["blackout_end"] and ts >= now + (hs["blackout_in"] or 0):
                cap = b
            else:
                cap = d["max_battery"]
            fly = self.L[min(ts, self.T)] - self.L[min(now, self.T)] + (self.lam / 9 + P["CB"]) * drain
            stick = P["STICK"] if self.goal.get(d["id"]) == hi else 0.0
            c = self.shortlist(d, at[hi], hi, ts, used)
            if c or free:
                ps = self.search(d, x, y, ts, b, cap, [], c + free, hi, ts)
                for p in self.shift(d, ps, hi, ts, orders):
                    out.append((p[0] - fly + stick, hi, p))
        out.sort(key=lambda q: (-q[0], q[1], q[2][3]))
        return [o for o in out if o[0] > 0][: P["POOL"]]

    def shift(self, d, plans, hi, ts, orders):
        """Re-price plans that need charging before the load."""
        res = []
        for p in plans[: P["POOL"]]:
            k = p[5]
            if k:
                loss = 0.0
                for i, oid in enumerate(p[3]):
                    o = orders.get(oid)
                    if o is None:
                        continue
                    h = self.hubs[hi]
                    n = math.ceil(max(0, math.hypot(o["x"] - h["x"], o["y"] - h["y"]) - 20) / d["max_speed"]) + 1 + 2 * i
                    loss += self.points(o, ts + n, ts) - self.points(o, ts + n + k, ts + k)
                p = (p[0] - max(0.0, loss),) + p[1:]
            res.append(p)
        res.sort(key=lambda q: (-q[0], q[3]))
        return res

    def assign(self, drones, pools):
        ids = [d["id"] for d in drones]

        def play(seq):
            taken, tot, pick = 0, 0.0, {}
            for i in seq:
                for v, hi, p in pools[i]:
                    if not taken & p[1]:
                        taken |= p[1]
                        tot += v
                        pick[i] = (v, hi, p)
                        break
            return tot, pick

        cur = sorted(ids, key=lambda i: (-(pools[i][0][0] if pools[i] else 0), i))
        best, pick = play(cur)
        if len(ids) > 1:
            for _ in range(P["SHUF"]):
                a, b = self.rng.randrange(len(ids)), self.rng.randrange(len(ids))
                if a == b:
                    continue
                q = list(cur)
                q.insert(b, q.pop(a))
                v, pk = play(q)
                if v >= best - 1e-9:
                    cur = q
                    if v > best + 1e-9:
                        best, pick = v, pk
        return pick

    # ---------------------------------------------------------------- joint planning
    # A plan gives every drone a queue of trips (hub, stops). Hub -1 is the trip in progress (or a pure scan).
    # The plan survives from tick to tick and is improved by removing and re-inserting orders fleet-wide.
    def juice(self, h, t, m):
        """Ticks needed at hub h from tick t to receive m charges, allowing for a blackout."""
        b = self.black[h]
        if t > self.now and P["PADQ"] and m:  # queue behind the drones already charging there
            t0, t = t, max(t, self.busy[h])
            m += t - t0
            t = t0
        if b is None or t > b[1] or t + m <= b[0]:
            return m
        got = max(0, b[0] - t)
        return b[1] + 1 - t + m - got

    def dark(self, h, t):
        """Ticks a drained drone would be stuck without power after landing at hub h at tick t."""
        b = self.black[h] if self.black else None
        if b is None or t > b[1]:
            return P["PADQ"] * max(0, self.busy[h] - t) if self.black else 0.0
        lit = max(0, b[0] - t)  # ticks left to recharge before the outage
        return (b[1] + 1 - max(t, b[0])) * max(0.0, 1.0 - lit / 8.0)

    def chain(self, D, t, x, y, tl, w, seq, nxt, lim, spare, frac):
        """Fly the stops in order and land. Returns (points, drain, end tick, x, y, hub, one_way) or None."""
        sp, base, _, _, sens, kh, _ = D
        leg, book, Lc, T = self.env.leg, self.book, self.L, self.T
        pts = e = 0.0
        for k in seq:
            o = book[k]
            if o["_scan"]:
                L = leg(sp, base, x, y, o["x"], o["y"], sens - 2.0, t)
                t += L[0]
                if L[0] >= FAR or L[5] or t < o["active_tick"] or t > o["expire_tick"]:
                    return None
                pts += o["_v"]
                e += L[3] + L[4] * w
                x, y = L[1], L[2]
                continue
            L = leg(sp, base, x, y, o["x"], o["y"], DROP, t)
            if L[0] >= FAR or L[5]:
                return None
            t += L[0]
            p = self.points(o, t, tl)
            if p <= 0.0:
                return None
            if kh and tl is not None and o["weight"] <= 7.5:
                p *= kh
            delivery = self.env.delivery_drain(L[1], L[2], t)
            if delivery >= NFZ_EXTRA_DRAIN:
                return None
            pts += p
            e += L[3] + L[4] * w + delivery
            w -= o["weight"]
            x, y = L[1], L[2]
            t += 1
        w = max(0.0, w)
        best = None
        near = sorted((math.hypot(x - h["x"], y - h["y"]), i) for i, h in enumerate(self.hubs))[:2]
        lb = self.lam / 9.0 + P["CB"]
        fade = min(1.0, max(0.0, (T - 30 - t) / 40.0))
        for i in ([nxt] if nxt >= 0 else []) + [q[1] for q in near]:
            h = self.hubs[i]
            L = leg(sp, base, x, y, h["x"], h["y"], DOCK, t)
            if L[0] >= FAR or L[5]:
                continue
            dr = L[3] + L[4] * w
            if (e + dr) * (1.0 + frac) + spare > lim:
                continue
            stuck = 0.0 if i == nxt else P["DARK"] * self.lam * fade * self.dark(i, t + L[0])
            c = stuck + Lc[min(t + L[0], T)] - Lc[min(t, T)] + lb * dr - self.pos[i] * fade
            if best is None or c < best[0]:
                best = (c, e + dr, t + L[0], L[1], L[2], i, stuck)
            if i == nxt:
                break
        left = T - t
        if left < 45 and nxt < 0 and not any(a < T and t <= b and math.hypot(x - zx, y - zy) <= r + 0.1
                                             for zx, zy, r, a, b in self.env.nfz):
            dr = 1.54 * left + 2.0
            if best is None or Lc[T] - Lc[min(t, T)] + P["CB"] * 0.6 * left < best[0]:
                return (pts, e + dr, T, x, y, -1, True)
        if best is None:
            return None
        return (pts - best[6] + self.pos[best[5]] * fade,) + best[1:6] + (False,)

    def trip(self, D, s, hub, seq, nxt, tl=None, deep=True):
        """Simulate one trip from state s. Returns (value, next state, first action) or None."""
        self.jwork += 1
        sp, base, maxp, maxb, _, _, _ = D
        t, x, y, b, h, w = s
        leg, book, act = self.env.leg, self.book, None
        val, b0, t0 = 0.0, b, t
        if hub >= 0:
            if h != hub:
                H = self.hubs[hub]
                L = leg(sp, base, x, y, H["x"], H["y"], DOCK, t)
                need, act = L[3] + (2.5 if h >= 0 else P["RESA"]), ("G", hub)
                if need > b:
                    if h < 0 or need > maxb:
                        return None
                    m = math.ceil((need - b) / 9.0)
                    k = self.juice(h, t, m)
                    b, t, act = min(maxb, b + 9.0 * m), t + k, ("C", k)
                    L = leg(sp, base, x, y, H["x"], H["y"], DOCK, t)
                if L[0] >= FAR or L[5] or L[3] + P["RESA"] > b:
                    return None
                t, x, y, b, h = t + L[0], L[1], L[2], b - L[3], hub
                val -= P["CB"] * L[3]
            w = 0.0
            for q in seq:
                o = book[q]
                w += o["weight"]
                r = o.get("_rdy", 0)
                if r > t:
                    t, act = r, act or ("C", r - t)
            if w > maxp + 1e-6:
                return None
        off = 1 if hub >= 0 else 0
        # The full reserve is a condition for leaving a hub. In the air it is there to be used: giving up a
        # delivery because the reserve shrank a little means flying home heavy, which costs even more.
        spare, frac = (P["RES"], P["RESF"]) if h >= 0 else (P["RESA"], P["RESFA"])
        k, bb, best = 0, b, None
        for _ in range(4):
            r = self.chain(D, t + k + off, x, y, t + k if off else tl, w, seq, nxt, maxb if h >= 0 else b, spare, frac)
            if r is None:
                break
            need = r[1] if r[6] else r[1] * (1.0 + frac) + spare
            if need <= bb + 1e-6:
                a = act or (("C", k) if k else ("L",) if off else ("S",))
                v = val + r[0] - P["CB"] * r[1]
                best = (v, (r[2], r[3], r[4], bb - r[1], r[5], 0.0), a)
                break
            if h < 0 or need > maxb:
                break
            m = math.ceil((need - b) / 9.0)
            bb, k = min(maxb, b + 9.0 * m), self.juice(h, t, m)
        o = book[seq[0]]
        if deep and w and not o["_scan"]:
            d0 = math.hypot(o["x"] - x, o["y"] - y)
            if d0 > 330.0:
                Lc, T, lb = self.L, self.T, self.lam / 9.0
                sc = best and best[0] - Lc[min(best[1][0], T)] - lb * (b0 - best[1][3])
                for v, H in enumerate(self.hubs):
                    a1, b1 = math.hypot(H["x"] - x, H["y"] - y), math.hypot(H["x"] - o["x"], H["y"] - o["y"])
                    if v == h or a1 < 60.0 or b1 >= d0 or a1 + b1 > 1.4 * d0 + 40.0:
                        continue
                    k, bb = 0, b
                    L = leg(sp, base, x, y, H["x"], H["y"], DOCK, t + off)
                    e1 = L[3] + L[4] * w
                    need = e1 * (1.0 + frac) + min(3.0, spare)
                    if need > bb:
                        if h < 0 or need > maxb:
                            continue
                        m = math.ceil((need - b) / 9.0)
                        bb, k = min(maxb, b + 9.0 * m), self.juice(h, t, m)
                        L = leg(sp, base, x, y, H["x"], H["y"], DOCK, t + k + off)
                        e1 = L[3] + L[4] * w
                    if L[0] >= FAR or L[5] or e1 + min(2.0, spare) > bb:
                        continue
                    r = self.trip(D, (t + k + off + L[0], L[1], L[2], bb - e1, v, w), -1, seq, nxt,
                                  t + k if off else tl, False)
                    if r is None:
                        continue
                    q = val + r[0] - P["CB"] * e1
                    s2 = q - Lc[min(r[1][0], T)] - lb * (b0 - r[1][3])
                    if sc is None or s2 > sc:
                        a = act or (("C", k) if k else ("L",) if off else ("V", v))
                        best, sc = (q, r[1], a), s2
        return best

    def run(self, i, trips):
        """Value of a drone's whole queue, the state before each trip, and its first action."""
        D, s, memo, v, states, first = self.jd[i], self.js[i], self.memo, 0.0, [], None
        b0 = s[3]
        n = len(trips)
        for q in range(n):
            hub, seq = trips[q]
            nxt = trips[q + 1][0] if q + 1 < n else -2
            key = (D[0], s, hub, seq, nxt)
            r = memo.get(key, 0)
            if r == 0:
                r = memo[key] = self.trip(D, s, hub, seq, nxt)
            if r is None:
                return None
            if q == 0:
                first = r[2]
            states.append(s)
            v += r[0]
            s = r[1]
        states.append(s)
        t = min(s[0], self.T)
        return (v - (self.L[t] - self.L[self.now]) * P["LAMC"][D[6]] * self.disc.get(i, 1.0) - self.lam / 9.0 * min(1.0, (self.T - t) / 40.0) * (b0 - s[3]), states, first)

    def put(self, o, cur, res):
        """Insert o at the best place in the fleet plan if that gains points."""
        key, scan = o["id"], o["_scan"]
        hub = -1 if scan else self.hid[o["hub_id"]]
        H, w, best = None if scan else self.hubs[hub], o["weight"], None
        run, book, exp = self.run, self.book, o["expire_tick"]
        dist = 0.0 if scan else math.hypot(o["x"] - H["x"], o["y"] - H["y"]) - 20.0
        for i, trips in cur.items():
            D = self.jd[i]
            if w > D[2]:
                continue
            v0, states = res[i][0], res[i][1]
            vm = D[0] + self.env.wmax
            n = len(trips)
            for q in range(n + 1):
                s = states[q]
                if not scan:
                    lag = 0.0 if s[4] == hub else (math.hypot(s[1] - H["x"], s[2] - H["y"]) - 25.0) / vm
                    ta = s[0] + lag + 1 + dist / vm
                    if ta > exp:
                        break
                    # Best case for this order here: skip if it cannot beat the place already found.
                    if best and self.points(o, math.ceil(ta), int(s[0] + lag)) <= best[0]:
                        if o["first_loaded_tick"] is None and not o["perishable"]:
                            break  # later trips are worth even less
                        continue
                if q < n and (trips[q][0] == hub or (scan and q == 0)):
                    h2, seq = trips[q]
                    if len(seq) < P["STOPS"] and (scan or sum(book[k]["weight"] for k in seq) + w <= D[2] + 1e-6):
                        for j in range(len(seq) + 1):
                            tr = trips[:q] + ((h2, seq[:j] + (key,) + seq[j:]),) + trips[q + 1:]
                            r = run(i, tr)
                            if r and (best is None or r[0] - v0 > best[0] + 1e-9):
                                best = (r[0] - v0, i, tr, r)
                if n < P["QUEUE"] and not (q == 0 and n and trips[0][0] == -1):
                    tr = trips[:q] + ((hub, (key,)),) + trips[q:]
                    r = run(i, tr)
                    if r and (best is None or r[0] - v0 > best[0] + 1e-9):
                        best = (r[0] - v0, i, tr, r)
        if best is None or best[0] <= 1e-6:
            return False
        cur[best[1]], res[best[1]] = best[2], best[3]
        return True

    def cut(self, cur, res, keys):
        """Remove orders from the plan. The removed ones are returned."""
        out = []
        for i in list(cur):
            tr = cur[i]
            if not any(k in keys for h, seq in tr for k in seq):
                continue
            new = []
            for q, (h, seq) in enumerate(tr):
                keep = tuple(k for k in seq if k not in keys or k in self.held)
                out += [k for k in seq if k not in keep]
                if keep:  # a trip left with only a scan needs no hub
                    new.append((-1 if all(self.book[k]["_scan"] for k in keep) else h, keep))
            r = self.run(i, tuple(new))
            if r is None:  # the queue only worked with these stops
                new = [q for q in new if q[0] == -1]
                out += [k for h, seq in tr for k in seq if k not in out and not any(k in q[1] for q in new)]
                r = self.run(i, tuple(new))
                if r is None:
                    return None
            cur[i], res[i] = tuple(new), r
        return out

    def joint(self, drones, info, orders, scans, hubs, now):
        env, rng = self.env, self.rng
        black = [None if h["blackout_end"] is None else (now + (h["blackout_in"] or 0), h["blackout_end"]) for h in hubs]
        # Tick by which the drained drones already at each hub will have used its pads.
        need = [0.0] * len(hubs)
        for d in drones:
            q = info[d["id"]]
            if q is not None and P["PADQ"]:
                need[q] += max(0.0, 0.6 * d["max_battery"] - d["battery"]) / 9.0
        busy = [now + int(n / h["charge_pads"]) if n / h["charge_pads"] >= 3.0 else 0 for n, h in zip(need, hubs)]
        self.busy = [b if abs(b - a) > 1 else a for a, b in zip(self.busy or busy, busy)]  # ignore jitter
        key = [b and b[1] for b in black] + self.busy
        if self.jenv is not env or key != self.bkey or len(self.memo) > 200000:
            self.jenv, self.memo, self.bkey, self.W = env, {}, key, self.W2
        self.black = black
        book = self.book = dict(orders)
        for z in scans:
            book[z["id"]] = z
        tot, nh = sum(self.dem), len(self.hubs)
        gate = self.gate = min(1.0, max(0.0, (1.0 - min(self.dem) * nh / tot - P["GATE"]) / 0.25))
        self.pos = [gate * P["JPHI"] * min(P["PHIX"], q / tot * nh) for q in self.dem]
        self.jd, self.js, cur, res, lost = {}, {}, {}, {}, {}
        self.held = {c for d in drones for c in d["cargo"]}
        taken = set()
        for d in drones:
            i, dock = d["id"], info[d["id"]]
            self.jd[i] = (d["max_speed"], BASE[d["drone_class"]], d["max_payload"], d["max_battery"], d["sensor_radius"],
                          1.0 - P["JKH"] if d["drone_class"] == "HEAVY" and P["JKH"] else 0.0,
                          ("SCOUT", "RUNNER", "HEAVY").index(d["drone_class"]))
            self.js[i] = (now, d["x"], d["y"], d["battery"], -1 if dock is None else dock, d["payload_weight"])
            mine = [c for c in d["cargo"] if c in orders]
            trips = []
            for h, seq in self.jplan.get(i, ()):
                if h == -1:
                    keep = [k for k in seq if k not in taken and (k in mine or (k in book and book[k]["_scan"]))]
                    if not trips:  # only the first trip can hold the cargo, a later one is a queued scan
                        keep += [c for c in mine if c not in keep]
                else:
                    keep = [k for k in seq if k not in taken and k in book and k not in self.held
                            and (book[k]["_scan"] or self.hid[book[k]["hub_id"]] == h)]
                if keep:
                    taken.update(keep)
                    trips.append((-1 if all(book[k]["_scan"] for k in keep) else h, tuple(keep)))
            if mine and not (trips and trips[0][0] == -1):
                trips.insert(0, (-1, tuple(mine)))
            r = self.run(i, tuple(trips))
            if r is None and mine:  # try other delivery orders, then fewer stops
                cand = [(h, s) for h, s in trips if h == -1][0][1]
                opts = [p for n in range(min(len(cand), 4), 0, -1) for p in itertools.permutations(cand, n)]
                got = [(q[0], p, q) for p, q in ((p, self.run(i, ((-1, p),))) for p in opts) if q]
                if got:
                    v, p, r = max(got, key=lambda q: (q[0], q[1]))
                    trips = [(-1, p)]
                else:
                    lost[i] = [orders[c] for c in mine]
                    trips = []
            while r is None and trips:
                trips.pop()
                r = self.run(i, tuple(trips))
            if i in lost:
                continue
            cur[i], res[i] = tuple(trips), r or self.run(i, ())
        # One ready drone per class and hub stays picky. Every further one is worth less idle, so its time is cheaper.
        crowd, old = {}, self.disc
        self.disc = {}
        if P["RHOI"]:  # a drone about to land without a further job will soon be ready there as well
            for d in drones:
                i = d["id"]
                if i in cur and info[i] is None and len(cur[i]) <= 1:
                    end = res[i][1][-1]
                    k = (end[4] if cur[i] else self.dest.get(i), d["drone_class"])
                    if end[0] - now <= P["SOON"]:
                        crowd[k] = crowd.get(k, 0) + P["RHOI"]
        for d in drones:
            i, dock = d["id"], info[d["id"]]
            if i not in cur or d["cargo"]:
                continue
            if cur[i]:
                self.disc[i] = old.get(i, 1.0)  # keep the price a job was accepted at until it is loaded
            elif dock is not None and d["battery"] > 0.5 * d["max_battery"]:
                k = (dock, d["drone_class"])
                self.disc[i] = max(P["RHOF"], P["RHO"] ** crowd.get(k, 0))
                crowd[k] = crowd.get(k, 0) + 1
            if self.disc.get(i, 1.0) != old.get(i, 1.0):
                res[i] = self.run(i, cur[i])
        planned = {k for tr in cur.values() for h, seq in tr for k in seq}
        free = [o for o in book.values() if o["id"] not in planned and o["id"] not in self.held]
        free.sort(key=lambda o: (-o["_v"], o["id"]))
        start = self.jwork
        # Flights follow the plan exactly, so nothing new can be gained until something changes.
        sig = (tuple(o["id"] for o in free), tuple((d["id"], info[d["id"]], len(d["cargo"])) for d in drones), len(lost))
        news = sig != self.jsig or self.jenv is not self.jold or now % 5 == 0
        self.jsig, self.jold = sig, self.jenv
        # CPU guard: the clock is not readable here, so count flight evaluations against an allowance per tick.
        tired = self.spent + env.work > P["JCAP"] * (now + 40)
        cap = P["JW"] // 8 if tired else P["JW"]
        limit = (3 if tired else P["JIT"] if now < 204 else P["JEND"]) if news else 0
        if news:
            free = [o for o in free if not self.put(o, cur, res)]
        rounds = 0
        while self.jwork - start < cap and rounds < limit and cur:
            rounds += 1
            plan = [k for tr in cur.values() for h, seq in tr for k in seq if k not in self.held]
            if not plan:
                break
            r = rng.random()
            if r < 0.6:
                a = book[plan[rng.randrange(len(plan))]]
                near = sorted(plan, key=lambda k: (math.hypot(book[k]["x"] - a["x"], book[k]["y"] - a["y"])
                                                   + (0.0 if book[k].get("hub_id") == a.get("hub_id") else 300.0), k))
                near = near[: 8]
                keys = {a["id"]} | {near[rng.randrange(len(near))] for _ in range(rng.randrange(1, 4))}
            else:
                ids = list(cur)
                pickd = {ids[rng.randrange(len(ids))] for _ in range(1 if r < 0.8 else 2)}
                keys = {k for i in pickd for h, seq in cur[i] for k in seq}
            c2, r2 = dict(cur), dict(res)
            out = self.cut(c2, r2, keys)
            if not out:
                continue
            pool = [book[k] for k in out]
            if free:
                pool += [free[rng.randrange(min(len(free), 12))] for _ in range(2)]
            pool = list({o["id"]: o for o in pool}.values())
            if rng.random() < 0.5:
                pool.sort(key=lambda o: (-o["_v"] * (0.6 + 0.8 * rng.random()), o["id"]))
            else:
                rng.shuffle(pool)
            left = [o for o in pool if not self.put(o, c2, r2)]
            if sum(q[0] for q in r2.values()) >= sum(q[0] for q in res.values()) - 1e-9:
                cur, res = c2, r2
                ids = {o["id"] for o in pool}
                free = sorted([o for o in free if o["id"] not in ids] + left, key=lambda o: (-o["_v"], o["id"]))
        acts, out = [], {}
        for d in drones:
            i = d["id"]
            self.dest[i] = None if i in lost else res[i][1][min(1, len(cur[i]))][4]
        self.fleet = [(d["id"], d["drone_class"], self.dest.get(d["id"])) for d in drones]
        for d in drones:
            i, dock = d["id"], info[d["id"]]
            if i in lost:
                acts.append(self.rescue(d, dock, hubs, now, lost[i]))
                continue
            trips = cur[i]
            if not trips:
                acts.append(self.rest(d, dock, hubs, now))
                continue
            (hub, seq), a = trips[0], res[i][2]
            if a[0] == "C":
                acts.append({"type": "CHARGE" if hubs[dock]["power_status"] != "OUTAGE" else "IDLE", "drone_id": i,
                             "hub_id": self.hubs[dock]["id"], "debug_label": f"charge_{a[1]}t"})
            elif a[0] in "GV":
                h, o = self.hubs[a[1]], book[seq[0]]
                acts.append(self.move(d, h["x"], h["y"], DOCK, now, ("to_" if a[0] == "G" else "via_") + h["id"], (o["x"], o["y"])))
            elif a[0] == "L":
                ids = [k for k in seq if not book[k]["_scan"]]
                acts.append({"type": "LOAD", "drone_id": i, "hub_id": self.hubs[dock]["id"], "order_ids": ids,
                             "debug_label": f"load_x{len(ids)}"})
                trips = ((-1, seq),) + trips[1:]
            else:
                o = book[seq[0]]
                if o["_scan"]:
                    acts.append(self.move(d, o["x"], o["y"], d["sensor_radius"] - 2.0, now, f"scan_{seq[0]}"))
                elif math.hypot(o["x"] - d["x"], o["y"] - d["y"]) <= DROP:
                    acts.append({"type": "DELIVER", "drone_id": i, "order_id": seq[0], "debug_label": "deliver"})
                    trips = (((-1, seq[1:]),) if len(seq) > 1 else ()) + trips[1:]
                else:
                    land = res[i][1][1][4]
                    n = book[seq[1]] if len(seq) > 1 else self.hubs[land] if land >= 0 else None
                    acts.append(self.move(d, o["x"], o["y"], DROP, now, f"drop_{seq[0]}", n and (n["x"], n["y"])))
            out[i] = trips
        self.jplan = out
        return acts

    # ---------------------------------------------------------------- actions
    def move(self, d, tx, ty, R, now, label, nxt=None):
        old = self.way.get(d["id"])
        sp, base, x, y = d["max_speed"], BASE[d["drone_class"]], d["x"], d["y"]
        cx, cy, wp = self.env.command(sp, base, x, y, tx, ty, R, now, old[1] if old and old[0] == (tx, ty) else None)
        self.way[d["id"]] = ((tx, ty), wp)
        if nxt and P["SLIDE"] and not wp and R <= DOCK and d["battery"] > 8.0:
            L = self.env.leg(sp, base, x, y, tx, ty, R, now)
            if L[0] == 1 and not L[5]:
                cx, cy = self.env.slide(sp, x, y, tx, ty, R, now, nxt) or (cx, cy)
        return {"type": "MOVE", "drone_id": d["id"], "x": cx, "y": cy, "debug_label": label}

    def act(self, d, dock, hub, plan, orders, hubs, now):
        did = d["id"]
        loads, seq, _, k = plan[2:6]
        if hub is not None and hub >= 0 and dock != hub:
            h = self.hubs[hub]
            return self.move(d, h["x"], h["y"], DOCK, now, f"to_{h['id']}")
        if dock is not None and k > 0:
            return {"type": "CHARGE", "drone_id": did, "hub_id": self.hubs[dock]["id"], "debug_label": f"precharge_{k}"}
        if loads:
            return {"type": "LOAD", "drone_id": did, "hub_id": self.hubs[dock]["id"], "order_ids": list(loads),
                    "debug_label": f"load_x{len(loads)}"}
        if seq[0][0] == "@":
            h = self.hubs[int(seq[0][1:])]
            return self.move(d, h["x"], h["y"], DOCK, now, f"via_{h['id']}")
        o = orders.get(seq[0])
        if o is None:
            z = self.zones[seq[0]]
            return self.move(d, z["x"], z["y"], d["sensor_radius"] - 2.0, now, f"scan_{seq[0]}")
        if math.hypot(o["x"] - d["x"], o["y"] - d["y"]) <= DROP:
            return {"type": "DELIVER", "drone_id": did, "order_id": o["id"], "debug_label": "deliver"}
        return self.move(d, o["x"], o["y"], DROP, now, f"drop_{o['id']}")

    def stand(self, hi):
        """Waiting point inside the dock circle towards the hub's usual destinations, or None if they are all around."""
        x, y, n = self.lean[hi]
        m = math.hypot(x, y)
        if not P["LEAN"] or m < P["LEAN"] * n:
            return None
        return self.hubs[hi]["x"] + 23.0 * x / m, self.hubs[hi]["y"] + 23.0 * y / m

    def rest(self, d, dock, hubs, now):
        """No delivery plan: top up, or move to a hub that lacks drones."""
        did, sp, base = d["id"], d["max_speed"], BASE[d["drone_class"]]
        phi, fade = self.phi(d), min(1.0, max(0.0, (self.T - 45 - now) / 40.0))
        best = None
        for hi, h in enumerate(self.hubs):
            if hi == dock:
                continue
            L = self.env.leg(sp, base, d["x"], d["y"], h["x"], h["y"], DOCK, now)
            if L[0] >= FAR or d["battery"] - L[3] < P["RES"] + P["RESF"] * L[3] or L[5]:
                continue
            v = phi[hi] * fade - P["DARK"] * self.lam * fade * self.dark(hi, now + L[0]) - 0.02 * L[0] - P["CB"] * L[3] + (0.3 if self.goal.get(did) == hi else 0.0)
            if best is None or v > best[0]:
                best = (v, hi)
        if dock is not None:
            h = hubs[dock]
            if best and best[0] > phi[dock] * fade + P["REPO"] and self.gate > 0:
                hi = best[1]
            else:
                self.goal.pop(did, None)
                if d["battery"] < d["max_battery"] and h["power_status"] != "OUTAGE":
                    return {"type": "CHARGE", "drone_id": did, "hub_id": h["id"], "debug_label": "charge"}
                p = self.stand(dock)
                if p and d["battery"] >= d["max_battery"] and now < 200 and math.hypot(p[0] - d["x"], p[1] - d["y"]) > 12.0 \
                        and not self.env.crosses(d["x"], d["y"], p[0], p[1], now):
                    cx, cy, ex, ey, _ = self.env.step(sp, d["x"], d["y"], p[0], p[1], 1.0, now)
                    if math.hypot(ex - h["x"], ey - h["y"]) <= DOCK - 0.5:
                        return {"type": "MOVE", "drone_id": did, "x": cx, "y": cy, "debug_label": "lean"}
                return {"type": "IDLE", "drone_id": did, "debug_label": "ready"}
        elif best:
            hi = best[1]
        else:
            return self.home(d, now, 0.0)
        self.goal[did] = self.dest[did] = hi
        self.fleet = [(i, c, hi if i == did else q) for i, c, q in self.fleet]
        t = self.hubs[hi]
        return self.move(d, t["x"], t["y"], DOCK, now, f"cover_{t['id']}", self.stand(hi))

    def home(self, d, now, w):
        """Emergency landing. Hovering until a storm has drifted past can be cheaper than pushing through it."""
        env, sp, base, x, y, b = self.env, d["max_speed"], BASE[d["drone_class"]], d["x"], d["y"], d["battery"]
        best, hover = None, 0.0
        for k in range(16):
            for h in self.hubs:
                L = env.leg(sp, base, x, y, h["x"], h["y"], DOCK, now + k)
                if L[0] >= FAR:
                    continue
                drain = hover + L[3] + L[4] * w
                # A comfortable margin first (then no closure crossing, then time), then the widest margin left.
                spare = b - drain
                late = L[0] + k + 0.3 * self.dark(self.hid[h["id"]], now + k + L[0])
                key = (0, L[5], late, h["id"]) if spare > 5.0 + 0.05 * drain else (1, -spare, L[5], h["id"])
                if best is None or key < best[0]:
                    best = (key, h, k)
            if best and best[0][:2] == (0, 0):
                break
            hover += 0.6 * (2.4 if env.in_storm(x, y, now + k) else 1.0) + (6.0 if env.in_nfz(x, y, now + k) else 0.0)
        if best is None or best[2] or (best[0][0] and self.T - now < 40 and b > 1.5 * (self.T - now)):
            return {"type": "IDLE", "drone_id": d["id"], "debug_label": "hold"}
        h = best[1]
        return self.move(d, h["x"], h["y"], DOCK, now, f"home_{h['id']}")

    def rescue(self, d, dock, hubs, now, cargo):
        """Loaded drone without a feasible delivery plan."""
        if dock is None:
            return self.home(d, now, d["payload_weight"])
        h = hubs[dock]
        if d["battery"] < d["max_battery"] and h["power_status"] != "OUTAGE":
            return {"type": "CHARGE", "drone_id": d["id"], "hub_id": h["id"], "debug_label": "charge_loaded"}
        return {"type": "UNLOAD", "drone_id": d["id"], "hub_id": h["id"], "order_ids": list(d["cargo"]),
                "debug_label": "unload"}
