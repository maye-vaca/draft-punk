"""Independent OCC checks; explicit input/output, never historical aggregate overwrite."""
import argparse
import FreeCAD as App
import Part
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def verify(directory):
    paths = sorted(directory.glob("*.FCStd"))
    if not paths:
        raise ValueError("No native FCStd files in the requested directory")
    results = []
    for path in paths:
        doc = App.openDocument(str(path))
        try:
            data = json.loads(doc.TrialMetadata.RawLayout)
            bodies = list(doc.Furniture.Group)
            wall_objects = [o for o in doc.Architecture.Group if o.Name != "FloorSlab"]
            clashes = []
            for i, body in enumerate(bodies):
                for other in bodies[i+1:]+wall_objects:
                    volume = body.Shape.common(other.Shape).Volume
                    if volume > .01:
                        clashes.append(dict(a=body.Name, b=other.Name, overlap_mm3=volume))
            clearances = []
            for item in data["items"]:
                x, y, w, d = (item[k] for k in ("x", "y", "w", "d"))
                side = item["front"]
                span = max(600, w if side in ("S", "N") else d)
                if side in ("S", "N"):
                    zone = (x+w/2-span/2, y-600 if side == "S" else y+d, span, 600)
                else:
                    zone = (x-600 if side == "W" else x+w, y+d/2-span/2, 600, span)
                a, b, s, t = zone
                probe = Part.makeBox(s, t, 100, App.Vector(a, b, 0))
                blockers = [o for o in bodies if o.Name != item["id"].title()]+wall_objects
                volume = sum(probe.common(o.Shape).Volume for o in blockers)
                clearances.append(dict(id=item["id"], front_probe_overlap_mm3=volume))
            if clashes or any(o["front_probe_overlap_mm3"] > .01 for o in clearances):
                raise ValueError(dict(name=path.stem, clashes=clashes, front_probes=clearances))
            results.append(dict(name=path.stem, native_reopened=True, occ_body_wall_clashes=clashes,
                                front_volume_probes=clearances))
        finally:
            App.closeDocument(doc.Name)
    return dict(scope="Only FCStd files in the explicitly supplied directory", records=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(ROOT.parent):
        raise ValueError("Write new verification outside the preserved trial example")
    if args.output.exists():
        raise FileExistsError(args.output)
    result = verify(args.directory)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
    print(json.dumps(result, indent=2))
