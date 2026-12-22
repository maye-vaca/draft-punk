"""Frozen trial geometry checks. No code, accessibility or design certification."""
import math
from collections import deque

SIZES = {"bed": (1400, 2000), "sofa": (2000, 850), "table": (900, 900),
         "kitchen": (600, 2300), "fridge": (600, 600), "wardrobe": (1600, 600),
         "shower": (1000, 1000), "toilet": (450, 700), "vanity": (800, 500)}
WET = {"shower", "toilet", "vanity"}
DUE = {1: set(), 2: WET | {"kitchen", "fridge"}, 3: set(SIZES)}
SIDES = ("S", "N", "W", "E")


def rect(o):
    return tuple(o[k] for k in ("x", "y", "w", "d"))


def contains(a, b):
    x, y, w, d = a
    u, v, s, t = b
    return x <= u and y <= v and u+s <= x+w and v+t <= y+d


def overlap(a, b):
    x, y, w, d = a
    u, v, s, t = b
    return max(0, min(x+w, u+s)-max(x, u)) * max(0, min(y+d, v+t)-max(y, v))


def walls(bounds, thick, door):
    x, y, w, d = bounds
    result = []
    for side, r in [("S", (x, y, w, thick)), ("N", (x, y+d-thick, w, thick)),
                    ("W", (x, y+thick, thick, d-2*thick)),
                    ("E", (x+w-thick, y+thick, thick, d-2*thick))]:
        if side != door["side"]:
            result.append(r)
        else:
            off, width = door["offset"], door["width"]
            if side in ("S", "N"):
                result += [(x, r[1], off, thick), (x+off+width, r[1], w-off-width, thick)]
            else:
                result += [(r[0], y+thick, thick, off-thick),
                           (r[0], y+off+width, thick, d-off-width-thick)]
    return [r for r in result if r[2] > 0 and r[3] > 0]


def portal(bounds, thick, door):
    """Return hinge, signs of inward quarter disk, landing, open door leaf."""
    x, y, w, d = bounds
    off, width, side = door["offset"], door["width"], door["side"]
    high = door["hinge"] == "high"
    along = off + (width if high else 0)
    if side in ("S", "N"):
        hx, hy = x+along, y+thick if side == "S" else y+d-thick
        sx, sy = (-1 if high else 1), (1 if side == "S" else -1)
        landing = (x+off, hy if side == "S" else hy-600, width, 600)
        leaf = (hx-10, min(hy, hy+sy*width), 20, width)
    else:
        hx, hy = x+thick if side == "W" else x+w-thick, y+along
        sx, sy = (1 if side == "W" else -1), (-1 if high else 1)
        landing = (hx if side == "W" else hx-600, y+off, 600, width)
        leaf = (min(hx, hx+sx*width), hy-10, width, 20)
    return (hx, hy), (sx, sy), landing, leaf


def sector_overlap(hinge, signs, radius, r):
    """Exact positive-area rectangle/quarter-disk intersection, ignoring tangency."""
    hx, hy = hinge
    sx, sy = signs
    x, y, w, d = r
    ax, bx = sorted(((x-hx)*sx, (x+w-hx)*sx))
    ay, by = sorted(((y-hy)*sy, (y+d-hy)*sy))
    ax, ay = max(0, ax), max(0, ay)
    return bx > ax and by > ay and ax*ax+ay*ay < radius*radius-0.01


def front(item):
    x, y, w, d = rect(item)
    side = item["front"]
    span = max(600, w if side in ("S", "N") else d)
    if side in ("S", "N"):
        return (x+w/2-span/2, y-600 if side == "S" else y+d, span, 600)
    return (x-600 if side == "W" else x+w, y+d/2-span/2, 600, span)


def disk_hits(px, py, radius, r):
    x, y, w, d = r
    dx, dy = max(x-px, 0, px-x-w), max(y-py, 0, py-y-d)
    return dx*dx+dy*dy < radius*radius-0.01


def schema(data, stage):
    assert isinstance(data, dict), "layout must be an object"
    assert isinstance(data.get("rationale", ""), str)
    b = data["bathroom"]
    for o in [b] + data["items"]:
        assert all(type(o[k]) is int and abs(o[k]) <= 20000 for k in ("x", "y", "w", "d"))
        assert o["w"] > 0 and o["d"] > 0
    assert len(data["items"]) <= 12
    assert len(data["windows"]) <= 4
    for o in [data["entry"], data["bath_door"]] + data["windows"]:
        assert o["side"] in SIDES and type(o["offset"]) is int
    for key in ("entry", "bath_door"):
        assert data[key]["hinge"] in ("low", "high")
    assert all(type(o["width"]) is int and o["width"] > 0 for o in data["windows"])
    assert len({o["id"] for o in data["windows"]}) == len(data["windows"])
    assert all(o["id"] in ("w1", "w2", "w3") for o in data["windows"])
    assert all(o["id"] in SIZES and o["front"] in SIDES for o in data["items"])
    assert {o["id"] for o in data["items"]} == DUE[stage], "stage program differs from exact due object IDs"
    assert len(data["items"]) == len(DUE[stage]), "duplicated object IDs"


def evaluate(data, stage=3, frozen=None):
    violations = []
    measured = {}
    def fail(code, ids, actual, limit, category="hard"):
        violations.append(dict(code=code, ids=ids, measured=actual, limit=limit, category=category))
    try:
        schema(data, stage)
    except (AssertionError, KeyError, TypeError, ValueError) as exc:
        fail("H_SCHEMA_PROGRAM", [], str(exc), f"Exact stage {stage} schema/program")
        return dict(stage=stage, hard_pass=False, guardrail_pass=False, feasible=False,
                    violations=violations, measurements=measured)
    if frozen:
        for key in ("bathroom", "entry", "bath_door", "windows"):
            if data[key] != frozen[key]:
                fail("H_FROZEN", [key], "changed", "retain accepted previous-stage geometry")
        now = {o["id"]: o for o in data["items"]}
        for old in frozen["items"]:
            if now.get(old["id"]) != old:
                fail("H_FROZEN", [old["id"]], "changed", "retain accepted previous-stage item")
    b = rect(data["bathroom"])
    x, y, w, d = b
    clear = (x+100, y+100, w-200, d-200)
    measured["bath_clear_mm"] = [w-200, d-200]
    if min(w-200, d-200) < 2000 or max(w-200, d-200) < 2200:
        fail("H_BATH_SIZE", ["bathroom"], [w-200, d-200], "clear >=2000 x 2200 either orientation")
    if not contains((200, 200, 5600, 7600), b):
        fail("H_CONTAIN", ["bathroom"], list(b), "outer bathroom inside [200,200,5800,7800]")
    entry, bath = dict(data["entry"], width=900), dict(data["bath_door"], width=800)
    layers = [((0, 0, 6000, 8000), 200, entry, "entry"), (b, 100, bath, "bath_door")]
    wall_rects = []
    portals = []
    for bounds, thick, door, key in layers:
        side, off, width = door["side"], door["offset"], door["width"]
        end = (bounds[2] if side in ("S", "N") else bounds[3])-width-200
        if not 200 <= off <= end:
            fail("H_DOOR_BOUNDS", [key], off, [200, end])
        rs = walls(bounds, thick, door)
        wall_rects.extend(rs)
        hinge, signs, landing, leaf = portal(bounds, thick, door)
        portals.append((hinge, signs, landing, leaf))
        if not contains((200, 200, 5600, 7600), landing):
            fail("H_DOOR_LANDING", [key], list(landing), "600-deep inward landing inside apartment")
        # Ignore the door's own wall at hinge, but never let another wall close the portal.
        other_walls = walls(b, 100, bath) if key == "entry" else walls((0, 0, 6000, 8000), 200, entry)
        hits = sum(overlap(landing, r) for r in other_walls)
        if hits:
            fail("H_DOOR_LANDING", [key, "walls"], hits, "zero landing/wall overlap mm2")
        for r in other_walls:
            if sector_overlap(hinge, signs, width, r):
                fail("H_DOOR_SWING", [key, "walls"], "quarter disk intersects another wall",
                     "zero wall intersection")
                break
    windows = data["windows"]
    if not 2 <= len(windows) <= 3:
        fail("H_WINDOWS", [o["id"] for o in windows], len(windows), "2 or 3")
    ext = [dict(entry, id="entry")] + windows
    for o in windows:
        limit = 6000 if o["side"] in ("S", "N") else 8000
        if not 1200 <= o["width"] <= 2400 or not 200 <= o["offset"] <= limit-o["width"]-200:
            fail("H_WINDOWS", [o["id"]], [o["offset"], o["width"]], "width1200..2400, >=200 end margins")
        off, width, side = o["offset"], o["width"], o["side"]
        strip = {"S": (off, 200, width, 100), "N": (off, 7700, width, 100),
                 "W": (200, off, 100, width), "E": (5700, off, 100, width)}[side]
        if any(overlap(strip, r) for r in walls(b, 100, bath)):
            fail("H_WINDOW_BATH_WALL", [o["id"], "bathroom"], "bath wall behind window",
                 "windows serve open area, no uncut bathroom wall behind glazing")
    for i, a in enumerate(ext):
        for c in ext[i+1:]:
            common = min(a["offset"]+a["width"], c["offset"]+c["width"])-max(a["offset"], c["offset"])
            if a["side"] == c["side"] and common > 0:
                fail("H_OPENING_SPANS", [a["id"], c["id"]], common, "overlap <=0 mm")
    items = data["items"]
    for item in items:
        oid, r = item["id"], rect(item)
        if sorted((r[2], r[3])) != sorted(SIZES[oid]):
            fail("H_ITEM_SIZE", [oid], [r[2], r[3]], list(SIZES[oid]) + ["or rotated"])
        if not contains((200, 200, 5600, 7600), r):
            fail("H_CONTAIN", [oid], list(r), "inside clear apartment")
        if (oid in WET and not contains(clear, r)) or (oid not in WET and overlap(b, r)):
            fail("H_ROOM_ASSIGNMENT", [oid, "bathroom"], list(r), "wet inside clear bath; dry outside outer bath")
        hits = sum(overlap(r, wr) for wr in wall_rects)
        if hits:
            fail("H_WALL", [oid, "walls"], hits, "zero overlap mm2")
        # A long cabinet's front is its long edge. Prevent declaring the thin end as working frontage.
        if oid in ("kitchen", "wardrobe", "sofa", "vanity") and (
            (item["front"] in ("S", "N") and item["w"] < item["d"]) or
            (item["front"] in ("W", "E") and item["d"] < item["w"])):
            fail("H_FRONT_ORIENTATION", [oid], item["front"], "long working edge must face clear space")
        if oid == "toilet" and (
            (item["front"] in ("S", "N") and item["w"] > item["d"]) or
            (item["front"] in ("W", "E") and item["d"] > item["w"])):
            fail("H_FRONT_ORIENTATION", [oid], item["front"], "450mm short end must face working space")
        zone = front(item)
        if not contains(clear if oid in WET else (200, 200, 5600, 7600), zone):
            fail("H_FRONT_SPACE", [oid], list(zone), "600-deep front zone inside own clear room")
        blockers = [(o["id"], overlap(zone, rect(o))) for o in items if o["id"] != oid]
        blockers += [("walls", sum(overlap(zone, r) for r in wall_rects))]
        for other, area in blockers:
            if area:
                fail("H_FRONT_SPACE", [oid, other], area, "zero front-zone overlap mm2")
        for (bounds, thick, door, key), (hinge, signs, landing, leaf) in zip(layers, portals):
            if overlap(landing, r):
                fail("H_DOOR_LANDING", [key, oid], overlap(landing, r), "zero 600-deep landing/item overlap mm2")
            if sector_overlap(hinge, signs, door["width"], r):
                fail("H_DOOR_SWING", [key, oid], "positive-area sector/rectangle intersection", "zero")
    for i, a in enumerate(items):
        for c in items[i+1:]:
            area = overlap(rect(a), rect(c))
            if area:
                fail("H_ITEM_OVERLAP", [a["id"], c["id"]], area, "zero overlap mm2")
    # Route/approach is a disclosed finite-grid guardrail, not an exact hard geometric proof.
    obstacles = wall_rects + [rect(o) for o in items] + [p[3] for p in portals]
    nodes = {(px, py) for px in range(500, 5501, 100) for py in range(500, 7501, 100)
             if not any(disk_hits(px, py, 300, r) for r in obstacles)}
    def center(r):
        return r[0]+r[2]/2, r[1]+r[3]/2
    start = center(portals[0][2])
    reached = {p for p in nodes if math.dist(p, start) <= 150}
    todo = deque(reached)
    while todo:
        px, py = todo.popleft()
        for q in ((px-100, py), (px+100, py), (px, py-100), (px, py+100)):
            if q in nodes and q not in reached and not any(
                disk_hits((px+q[0])/2, (py+q[1])/2, 300, r) for r in obstacles):
                reached.add(q)
                todo.append(q)
    bath_target = center(portals[1][2])
    if not any(math.dist(q, bath_target) <= 150 for q in reached):
        fail("G_ROUTE", ["entry", "bath_door"], "no connected sampled route",
             "600mm disk,100mm grid,midpoint edge tests", "guardrail")
    for item in items:
        target = center(front(item))
        if not any(math.dist(q, target) <= 150 for q in reached):
            fail("G_FRONT_ROUTE", [item["id"]], "declared front center unreachable",
                 "reachable600mm disk within150mm of front-zone center", "guardrail")
    for win in windows:
        off, width, side = win["offset"], win["width"], win["side"]
        band = {"S": (off, 200, width, 600), "N": (off, 7200, width, 600),
                "W": (200, off, 600, width), "E": (5200, off, 600, width)}[side]
        for item in items:
            if item["id"] in ("wardrobe", "fridge") and overlap(band, rect(item)):
                fail("P_WINDOW_BUFFER", [item["id"], win["id"]], overlap(band, rect(item)),
                     "prefer zero tall-item overlap within600mm window band", "preference")
    hard = not any(v["category"] == "hard" for v in violations)
    guard = not any(v["category"] == "guardrail" for v in violations)
    measured["reachable_grid_cells"] = len(reached)
    return dict(stage=stage, hard_pass=hard, guardrail_pass=guard, feasible=hard and guard,
                violations=violations, measurements=measured)
