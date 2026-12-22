"""Bounded deterministic finite-domain search. No model-generated code or coordinates."""
import hashlib
import json
import math
import sys
import time
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent/"guardrail_trial"
sys.path.insert(0, str(OLD))
from checker import (SIZES, WET, contains, disk_hits, evaluate, front, overlap,
                     portal, rect, sector_overlap, walls)

CORNERS = ("SW", "SE", "NW", "NE")
SIDES = ("S", "N", "W", "E")
PRIORITIES = ("open_center", "sleep_privacy", "kitchen_daylight")
CLEAR = (200, 200, 5600, 7600)
MAX_NODES = 60000
MAX_CHECKS = 120
MAX_SECONDS = 45


def validate_intent(data):
    if not isinstance(data, dict) or set(data) != {
            "bath_corner", "sleep_corner", "kitchen_side", "window_sides", "priority", "reason"}:
        raise ValueError("Exact design-intent object required")
    if data["bath_corner"] not in CORNERS or data["sleep_corner"] not in CORNERS:
        raise ValueError("Unknown corner")
    if data["bath_corner"] == data["sleep_corner"]:
        raise ValueError("Bath and sleep corners must differ")
    if data["kitchen_side"] not in SIDES or data["priority"] not in PRIORITIES:
        raise ValueError("Unknown kitchen side or ranking priority")
    if not isinstance(data["window_sides"], list) or len(data["window_sides"]) != 2:
        raise ValueError("Exactly two window sides required")
    if any(s not in SIDES for s in data["window_sides"]) or len(set(data["window_sides"])) != 2:
        raise ValueError("Window sides must be distinct valid sides")
    if not isinstance(data["reason"], str) or not 1 <= len(data["reason"]) <= 500:
        raise ValueError("Design reason must be 1..500 characters")
    return data


def quadrant(x, y):
    return ("N" if y >= 4000 else "S")+("E" if x >= 3000 else "W")


def dimensions_match_front(name, w, d, side):
    if name in ("kitchen", "wardrobe", "sofa", "vanity"):
        return (w >= d) if side in ("S", "N") else (d >= w)
    if name == "toilet":
        return (w <= d) if side in ("S", "N") else (d <= w)
    return True


def points(lo, hi, step=200):
    return sorted(set([lo, hi]+list(range(lo, hi+1, step)))) if hi >= lo else []


def windows_for(b, entry, requested):
    """Choose actual openings on AI-selected walls, not hidden wall substitution."""
    bx, by, bw, bd = b
    result = []
    for side in requested:
        length = 6000 if side in ("S", "N") else 8000
        candidates = []
        for width in (1600, 1200, 2000, 2400):
            for off in points(200, length-width-200):
                strip = {"S": (off, 200, width, 100), "N": (off, 7700, width, 100),
                         "W": (200, off, 100, width), "E": (5700, off, 100, width)}[side]
                if overlap(strip, b):
                    continue
                if side == entry["side"] and min(off+width, entry["offset"]+900) > max(off, entry["offset"]):
                    continue
                center = abs(off+width/2-length/2)
                candidates.append(((abs(width-1600), center, off), off, width))
        if not candidates:
            return None
        _, off, width = min(candidates)
        result.append(dict(id=f"w{len(result)+1}", side=side, offset=off, width=width))
    return result


def envelopes(intent):
    corner = intent["bath_corner"]
    # More generous than the minimum clear bath; still within the original studio footprint.
    for bw, bd in ((2600, 2800), (2800, 2600), (2800, 2800)):
        bx = 200 if corner.endswith("W") else 5800-bw
        by = 200 if corner.startswith("S") else 7800-bd
        b = (bx, by, bw, bd)
        inward = ("E" if corner.endswith("W") else "W",
                  "N" if corner.startswith("S") else "S")
        for door_side in inward:
            length = bw if door_side in ("S", "N") else bd
            for door_off in sorted(points(400, length-1200, 400), key=lambda v: (abs(v-(length-800)/2), v)):
                for hinge in ("low", "high"):
                    bath_door = dict(side=door_side, offset=door_off, hinge=hinge)
                    for entry_off in (650, 4350, 2650, 1650, 3650):
                        for entry_hinge in ("low", "high"):
                            entry = dict(side="S", offset=entry_off, hinge=entry_hinge)
                            win = windows_for(b, entry, intent["window_sides"])
                            if win is None:
                                continue
                            data = dict(rationale=intent["reason"], bathroom=dict(zip(("x", "y", "w", "d"), b)),
                                        entry=entry, bath_door=bath_door, windows=win, items=[])
                            if evaluate(data, 1)["feasible"]:
                                yield data


def static_context(data):
    b = rect(data["bathroom"])
    layers = [((0, 0, 6000, 8000), 200, dict(data["entry"], width=900)),
              (b, 100, dict(data["bath_door"], width=800))]
    wr = [r for bounds, thick, door in layers for r in walls(bounds, thick, door)]
    portals = [(door["width"], portal(bounds, thick, door)) for bounds, thick, door in layers]
    return wr, portals


def legal_static(item, data, context):
    name, body = item["id"], rect(item)
    b = rect(data["bathroom"])
    room = (b[0]+100, b[1]+100, b[2]-200, b[3]-200) if name in WET else CLEAR
    zone = front(item)
    wr, portals = context
    if not contains(room, body) or not contains(room, zone):
        return False
    if name not in WET and (overlap(b, body) or overlap(b, zone)):
        return False
    if any(overlap(body, r) or overlap(zone, r) for r in wr):
        return False
    for width, (hinge, signs, landing, leaf) in portals:
        if overlap(body, landing) or sector_overlap(hinge, signs, width, body):
            return False
    return True


def score(item, intent, data):
    x, y, w, d = rect(item)
    center = (x+w/2, y+d/2)
    perimeter = min(x-200, y-200, 5800-x-w, 7800-y-d)
    if intent["priority"] == "sleep_privacy" and item["id"] == "bed":
        rank = -math.dist(center, (data["entry"]["offset"]+450, 200))
    elif intent["priority"] == "kitchen_daylight" and item["id"] == "kitchen":
        centers = [({"S": (o["offset"]+o["width"]/2, 200),
                     "N": (o["offset"]+o["width"]/2, 7800),
                     "W": (200, o["offset"]+o["width"]/2),
                     "E": (5800, o["offset"]+o["width"]/2)})[o["side"]] for o in data["windows"]]
        rank = min(math.dist(center, p) for p in centers)
    elif item["id"] == "table":
        rank = math.dist(center, (3000, 4300))
    else:
        rank = perimeter
    return rank, x, y, w, d, item["front"]


def candidates(name, data, intent, context):
    b = rect(data["bathroom"])
    room = (b[0]+100, b[1]+100, b[2]-200, b[3]-200) if name in WET else CLEAR
    rx, ry, rw, rd = room
    result = {}
    for w, d in sorted(set((SIZES[name], SIZES[name][::-1]))):
        positions = set()
        for x in points(rx, rx+rw-w):
            positions.update(((x, ry), (x, ry+rd-d)))
        for y in points(ry, ry+rd-d):
            positions.update(((rx, y), (rx+rw-w, y)))
        if name == "table":
            positions.update((x, y) for x in points(rx+600, rx+rw-w-600, 400)
                             for y in points(ry+600, ry+rd-d-600, 400))
        for x, y in positions:
            if name == "bed" and quadrant(x+w/2, y+d/2) != intent["sleep_corner"]:
                continue
            if name == "kitchen":
                side = intent["kitchen_side"]
                if not {"S": y == ry, "N": y+d == ry+rd,
                        "W": x == rx, "E": x+w == rx+rw}[side]:
                    continue
            for side in SIDES:
                if name == "kitchen" and side != {"N": "S", "S": "N", "E": "W", "W": "E"}[intent["kitchen_side"]]:
                    continue
                if not dimensions_match_front(name, w, d, side):
                    continue
                item = dict(id=name, x=x, y=y, w=w, d=d, front=side)
                if legal_static(item, data, context):
                    result[(x, y, w, d, side)] = item
    return sorted(result.values(), key=lambda o: score(o, intent, data))


def compatible(a, b):
    return not (overlap(rect(a), rect(b)) or overlap(front(a), rect(b)) or overlap(front(b), rect(a)))


def partial_route(data, chosen, context):
    """Monotonic pruning using the existing screen's exact grid/targets, not a new acceptance rule."""
    wr, portals = context
    obstacles = wr+[p[1][3] for p in portals]+[rect(o) for o in chosen.values()]
    nodes = {(x, y) for x in range(500, 5501, 100) for y in range(500, 7501, 100)
             if not any(disk_hits(x, y, 300, r) for r in obstacles)}
    def center(r):
        return r[0]+r[2]/2, r[1]+r[3]/2
    start = center(portals[0][1][2])
    reached = {p for p in nodes if math.dist(p, start) <= 150}
    queue = deque(reached)
    while queue:
        x, y = queue.popleft()
        for q in ((x-100, y), (x+100, y), (x, y-100), (x, y+100)):
            if q in nodes and q not in reached and not any(
                    disk_hits((x+q[0])/2, (y+q[1])/2, 300, r) for r in obstacles):
                reached.add(q)
                queue.append(q)
    targets = [center(portals[1][1][2])]+[center(front(o)) for o in chosen.values()]
    return all(any(math.dist(q, target) <= 150 for q in reached) for target in targets)


def intent_check(data, intent):
    """Hard local-AI choices are checked separately from the unchanged layout screen."""
    bath = data["bathroom"]
    bed = next(o for o in data["items"] if o["id"] == "bed")
    kitchen = next(o for o in data["items"] if o["id"] == "kitchen")
    side = intent["kitchen_side"]
    return dict(
        bath_corner=quadrant(bath["x"]+bath["w"]/2, bath["y"]+bath["d"]/2) == intent["bath_corner"],
        sleep_corner=quadrant(bed["x"]+bed["w"]/2, bed["y"]+bed["d"]/2) == intent["sleep_corner"],
        kitchen_side=({"S": kitchen["y"] == 200, "N": kitchen["y"]+kitchen["d"] == 7800,
                       "W": kitchen["x"] == 200, "E": kitchen["x"]+kitchen["w"] == 5800}[side]
                      and kitchen["front"] == {"N": "S", "S": "N", "E": "W", "W": "E"}[side]),
        window_sides=[o["side"] for o in data["windows"]] == intent["window_sides"])


def solve(intent, max_nodes=MAX_NODES, max_checks=MAX_CHECKS, max_seconds=MAX_SECONDS):
    validate_intent(intent)
    started = time.monotonic()
    stats = dict(nodes=0, full_checks=0, envelopes=0, candidate_counts=[], route_prunes=0,
                 rejection_codes={}, stop="search_exhausted")
    def available():
        return (stats["nodes"] < max_nodes and stats["full_checks"] < max_checks
                and time.monotonic()-started < max_seconds)
    def finish(layout=None, check=None):
        stats["elapsed_seconds"] = round(time.monotonic()-started, 3)
        if layout is None and not available():
            stats["stop"] = "bounded_search_limit"
        return dict(intent=intent, layout=layout, check=check, stats=stats,
                    intent_checks=intent_check(layout, intent) if layout else None,
                    solver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if not available():
        return finish()
    for data in envelopes(intent):
        if not available():
            break
        stats["envelopes"] += 1
        context = static_context(data)
        domains = {name: candidates(name, data, intent, context) for name in sorted(SIZES)}
        stats["candidate_counts"].append({k: len(v) for k, v in domains.items()})
        if not all(domains.values()):
            continue
        cache = {}
        def mask_for(name, i, other):
            key = name, i, other
            if key not in cache:
                cache[key] = sum(1 << j for j, b in enumerate(domains[other])
                                 if compatible(domains[name][i], b))
            return cache[key]
        answer = None
        lastcheck = None
        def visit(remaining, chosen):
            nonlocal answer, lastcheck
            if not available():
                return False
            stats["nodes"] += 1
            if not remaining:
                stats["full_checks"] += 1
                candidate = dict(data, items=[chosen[n] for n in sorted(chosen)])
                check = evaluate(candidate)
                lastcheck = check
                if check["feasible"]:
                    answer = candidate, check
                    return True
                stats["rejection_codes"] = dict(Counter(stats["rejection_codes"])+Counter(
                    v["code"] for v in check["violations"]))
                return False
            if chosen and not partial_route(data, chosen, context):
                stats["route_prunes"] += 1
                return False
            name = min(remaining, key=lambda n: (remaining[n].bit_count(), n))
            bits = remaining[name]
            while bits and available():
                bit = bits & -bits
                bits -= bit
                i = bit.bit_length()-1
                following = {n: available_bits & mask_for(name, i, n)
                             for n, available_bits in remaining.items() if n != name}
                if all(following.values()) and visit(following, dict(chosen, **{name: domains[name][i]})):
                    return True
            return False
        if visit({n: (1 << len(v))-1 for n, v in domains.items()}, {}):
            stats["stop"] = "screen_pass"
            return finish(*answer)
    return finish()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("intent")
    parser.add_argument("output")
    args = parser.parse_args()
    result = solve(json.loads(Path(args.intent).read_text()))
    Path(args.output).write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k not in ("layout", "stats")}, indent=2))
    print(json.dumps(result["stats"], indent=2))
