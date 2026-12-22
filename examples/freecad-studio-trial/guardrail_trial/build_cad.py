"""Deterministic native FreeCAD authoring; consumes data, never generated code."""
import FreeCAD as App
import Part
from FreeCAD import Vector as V
import json
import math
from pathlib import Path
from checker import schema, evaluate, rect, walls, portal, front

ROOT = Path(__file__).resolve().parent
OUT = ROOT/"renders"


def sources():
    yield "reference", json.loads((ROOT/"reference.json").read_text()), 3, None, "REFERENCE_NOT_LOCAL"
    for phase in ("explore", "confirm"):
        folder = ROOT/phase
        if not folder.exists():
            continue
        for result_path in sorted(folder.glob("*/result.json")):
            result = json.loads(result_path.read_text())
            if "last_layout" not in result:
                continue
            data = json.loads((folder/result["last_layout"]).read_text())
            stage = json.loads((folder/result["last_check"]).read_text())["stage"]
            status = "FINAL_SCREEN_PASS" if result["final_feasible"] else "REJECTED_OR_INCOMPLETE"
            yield phase+"_"+result_path.parent.name, data, stage, result, status


def build(name, data, stage, result, status):
    OUT.mkdir(exist_ok=True)
    schema(data, stage)
    doc = App.newDocument("Studio_"+name)
    doc.Label = name+" - "+status
    groups = {g: doc.addObject("App::DocumentObjectGroup", g)
              for g in ("Architecture", "Furniture", "Glazing", "ConstructionOperands",
                        "PlanAnnotations", "FrontClearance")}
    def box(label, r, h, group, z=0):
        x, y, w, d = r
        obj = doc.addObject("Part::Box", label)
        obj.Length, obj.Width, obj.Height = w, d, h
        obj.Placement.Base = V(x, y, z)
        groups[group].addObject(obj)
        return obj
    def wire(label, r, group):
        x, y, w, d = r
        o = doc.addObject("Part::Feature", label)
        o.Shape = Part.makePolygon([V(x, y, 15), V(x+w, y, 15), V(x+w, y+d, 15),
                                   V(x, y+d, 15), V(x, y, 15)])
        groups[group].addObject(o)
    box("FloorSlab", (0, 0, 6000, 8000), 150, "Architecture", -150)
    entry, bath = dict(data["entry"], width=900), dict(data["bath_door"], width=800)
    b = rect(data["bathroom"])
    layers = [((0, 0, 6000, 8000), 200, entry, "External"),
              (b, 100, bath, "Bathroom")]
    for bounds, thick, door, label in layers:
        for i, r in enumerate(walls(bounds, thick, door)):
            box(label+f"Wall{i}", r, 2700, "Architecture")
        x, y, w, d = bounds
        off, width, side = door["offset"], door["width"], door["side"]
        span = {"S": (x+off, y, width, thick), "N": (x+off, y+d-thick, width, thick),
                "W": (x, y+off, thick, width), "E": (x+w-thick, y+off, thick, width)}[side]
        box(label+"Header", span, 600, "Architecture", 2100)
        hinge, signs, landing, leaf = portal(bounds, thick, door)
        hx, hy = hinge
        sx, sy = signs
        angles = {(1, 1): (0, 90), (-1, 1): (90, 180),
                  (-1, -1): (180, 270), (1, -1): (270, 360)}[signs]
        def p(angle):
            return V(hx+width*math.cos(math.radians(angle)),
                     hy+width*math.sin(math.radians(angle)), 10)
        a0, a1 = angles
        arc = Part.Arc(p(a0), p((a0+a1)/2), p(a1)).toShape()
        endpoint = V(hx, hy+sy*width, 10) if side in ("S", "N") else V(hx+sx*width, hy, 10)
        swing = doc.addObject("Part::Feature", label+"Swing")
        swing.Shape = Part.makeCompound([arc, Part.makeLine(V(hx, hy, 10), endpoint)])
        groups["PlanAnnotations"].addObject(swing)
        wire(label+"Landing", landing, "FrontClearance")
    doc.recompute()
    for i, win in enumerate(data["windows"]):
        off, width, side = win["offset"], win["width"], win["side"]
        r = {"S": (off, -10, width, 220), "N": (off, 7790, width, 220),
             "W": (-10, off, 220, width), "E": (5790, off, 220, width)}[side]
        for j, wall in enumerate(list(groups["Architecture"].Group)):
            if not (wall.Name.startswith("External") or wall.Name.startswith("WindowCut")):
                continue
            tool = box(f"WindowVoid{i}_{j}", r, 1300, "ConstructionOperands", 900)
            doc.recompute()
            if wall.Shape.common(tool.Shape).Volume <= .01:
                doc.removeObject(tool.Name)
                continue
            cut = doc.addObject("Part::Cut", f"WindowCut{i}_{j}")
            cut.Base, cut.Tool = wall, tool
            groups["Architecture"].removeObject(wall)
            groups["ConstructionOperands"].addObject(wall)
            groups["Architecture"].addObject(cut)
            wall.Visibility = tool.Visibility = False
            doc.recompute()
        gr = {"S": (off, 80, width, 40), "N": (off, 7880, width, 40),
              "W": (80, off, 40, width), "E": (5880, off, 40, width)}[side]
        box("Glazing"+str(i), gr, 1260, "Glazing", 920)
    heights = dict(bed=580, sofa=800, kitchen=900, fridge=1850, table=740,
                   wardrobe=2100, shower=100, toilet=750, vanity=850)
    for o in data["items"]:
        box(o["id"].title(), rect(o), heights[o["id"]], "Furniture")
        wire(o["id"].title()+"Front", front(o), "FrontClearance")
        label = doc.addObject("App::Annotation", o["id"]+"Label")
        label.LabelText = [o["id"]+" / front "+o["front"]]
        label.Position = V(o["x"], o["y"]+o["d"]/2, 20)
        groups["PlanAnnotations"].addObject(label)
    note = doc.addObject("App::Annotation", "TrialStatus")
    note.LabelText = [name, status, "CONCEPT - NOT CODE APPROVAL"]
    note.Position = V(0, 8500, 20)
    groups["PlanAnnotations"].addObject(note)
    meta = doc.addObject("App::FeaturePython", "TrialMetadata")
    for key, value in dict(RawLayout=json.dumps(data), Status=status,
                           Source="manual checker fixture" if name == "reference" else "raw local model data").items():
        meta.addProperty("App::PropertyString", key)
        setattr(meta, key, value)
    groups["ConstructionOperands"].Visibility = False
    groups["FrontClearance"].Visibility = False
    doc.recompute()
    path = OUT/(name+".FCStd")
    doc.saveAs(str(path))
    App.closeDocument(doc.Name)
    doc = App.openDocument(str(path))
    doc.recompute()
    solid_objects = [o for group in ("Architecture", "Furniture", "Glazing")
                     for o in doc.getObject(group).Group]
    assert all(o.Shape.isValid() and len(o.Shape.Solids) for o in solid_objects)
    assert [doc.FloorSlab.Length.Value, doc.FloorSlab.Width.Value] == [6000, 8000]
    for o in data["items"]:
        native = doc.getObject(o["id"].title())
        assert [native.Placement.Base.x, native.Placement.Base.y,
                native.Length.Value, native.Width.Value] == list(rect(o))
    arch = [o for o in doc.Architecture.Group if o.Name != "FloorSlab"]
    def occupied(x, y, z):
        return any(o.Shape.isInside(V(x, y, z), .01, True) for o in arch)
    voids = []
    for bounds, thick, door, label in layers:
        x, y, w, d = bounds
        off, width, side = door["offset"], door["width"], door["side"]
        checks = []
        for t in (1, width/2, width-1):
            px, py = {"S": (x+off+t, y+thick/2), "N": (x+off+t, y+d-thick/2),
                      "W": (x+thick/2, y+off+t), "E": (x+w-thick/2, y+off+t)}[side]
            checks += [not occupied(px, py, z) for z in (1, 1200, 2099)]
        voids.append(dict(door=label, sampled_wall_void_clear=all(checks)))
    if status in ("FINAL_SCREEN_PASS", "REFERENCE_NOT_LOCAL"):
        assert all(o["sampled_wall_void_clear"] for o in voids), voids
    geometry = dict(name=name, stage=stage, status=status, raw_positions_preserved=True,
                    native_reopened=True, individual_solids_valid=True, object_count=len(doc.Objects),
                    door_void_checks=voids, freecad_version=App.Version(), groups={})
    plane = Part.makePlane(10000, 12000, V(-2000, -2000, 1200))
    for group in ("Architecture", "Furniture", "Glazing", "PlanAnnotations", "FrontClearance"):
        edges = []
        for obj in doc.getObject(group).Group:
            if not hasattr(obj, "Shape") or obj.Name == "FloorSlab":
                continue
            shape = obj.Shape.section(plane) if group == "Architecture" else obj.Shape
            edges.extend([[v.x, v.y] for v in edge.discretize(Deflection=2.0)] for edge in shape.Edges)
        geometry["groups"][group] = edges
    (OUT/(name+".geometry.json")).write_text(json.dumps(geometry))
    (OUT/(name+".layout.json")).write_text(json.dumps(data, indent=2))
    check = evaluate(data, stage) if result is None else json.loads(
        (ROOT/name.split("_", 1)[0]/result["last_check"]).read_text())
    if result:
        check["run_result"] = result
    (OUT/(name+".check.json")).write_text(json.dumps(check, indent=2))
    print("SAVED/CLOSED/REOPENED", name, status, len(doc.Objects), flush=True)
    App.closeDocument(doc.Name)
    return geometry


if __name__ == "__main__":
    results = []
    for name, data, stage, result, status in sources():
        try:
            results.append(build(name, data, stage, result, status))
        except (AssertionError, KeyError, TypeError, ValueError) as exc:
            if status in ("FINAL_SCREEN_PASS", "REFERENCE_NOT_LOCAL"):
                raise
            results.append(dict(name=name, export_failed=str(exc), status=status))
    (OUT/"cad_verification.json").write_text(json.dumps([
        {k: v for k, v in o.items() if k != "groups"} for o in results], indent=2))
