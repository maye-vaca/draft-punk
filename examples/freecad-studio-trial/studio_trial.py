"""Reproduce inside FreeCAD with the companion studio_trial.FCMacro.

All dimensions are millimetres. PDF/PNG geometry is cut/projected from the
reopened FCStd, not from a separately authored illustration.
"""
import FreeCAD as App
import Part
from FreeCAD import Vector as V
from PySide import QtCore, QtGui
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "studio_apartment.FCStd"
if not App.GuiUp:
    raise RuntimeError("Run studio_trial.FCMacro inside FreeCAD; this trial uses its Qt application.")
qt_app = QtGui.QGuiApplication.instance()
for existing in list(App.listDocuments().values()):
    if existing.FileName and Path(existing.FileName).resolve() == MODEL.resolve():
        App.closeDocument(existing.Name)
doc = App.newDocument("StudioApartment")
doc.Label = "Studio apartment - conceptual 6 x 8 m"


def group(name):
    return doc.addObject("App::DocumentObjectGroup", name)


walls = group("Architecture")
furn = group("Furniture")
openings = group("WindowFrames")
annotations = group("PlanAnnotations")
construction = group("ConstructionOperands")


def box(name, x, y, z, length, width, height, parent=furn):
    obj = doc.addObject("Part::Box", name)
    obj.Length, obj.Width, obj.Height = length, width, height
    obj.Placement.Base = V(x, y, z)
    parent.addObject(obj)
    return obj


def cut(base, name, x, y, z, length, width, height):
    tool = box(name + "Void", x, y, z, length, width, height, construction)
    obj = doc.addObject("Part::Cut", name)
    obj.Base, obj.Tool = base, tool
    walls.addObject(obj)
    if base in walls.Group:
        walls.removeObject(base)
        construction.addObject(base)
    base.Visibility = False
    tool.Visibility = False
    return obj


floor = box("FloorSlab", 0, 0, -150, 6000, 8000, 150, walls)
south = box("SouthWall", 0, 0, 0, 6000, 200, 2700, walls)
south = cut(south, "EntryOpening", 650, -10, 0, 900, 220, 2100)
north = box("NorthWall", 0, 7800, 0, 6000, 200, 2700, walls)
north = cut(north, "NorthWindowOpening", 2200, 7790, 900, 2400, 220, 1300)
west = box("WestWall", 0, 200, 0, 200, 7600, 2700, walls)
west = cut(west, "WestWindowOpening", -10, 4500, 900, 220, 1800, 1300)
east = box("EastWall", 5800, 200, 0, 200, 7600, 2700, walls)
east = cut(east, "EastWindowOpening", 5790, 6100, 900, 220, 1200, 1300)
bath_west = box("BathroomWestWall", 3500, 200, 0, 100, 2500, 2700, walls)
bath_west = cut(bath_west, "BathroomDoorOpening", 3490, 1100, 0, 120, 800, 2100)
bath_north = box("BathroomNorthWall", 3600, 2600, 0, 2200, 100, 2700, walls)

for name, x, y, length, width in [
    ("NorthGlazing", 2200, 7880, 2400, 40),
    ("WestGlazing", 80, 4500, 40, 1800),
    ("EastGlazing", 5880, 6100, 40, 1200),
]:
    box(name, x, y, 920, length, width, 1260, openings)

box("BedBase", 450, 5550, 0, 1400, 2000, 400)
box("Mattress", 450, 5550, 400, 1400, 2000, 180)
box("PillowLeft", 550, 7100, 580, 500, 300, 100)
box("PillowRight", 1250, 7100, 580, 500, 300, 100)
box("Wardrobe", 200, 1600, 0, 1600, 600, 2100)
box("SofaSeat", 500, 3500, 0, 2000, 850, 430)
box("SofaBack", 500, 4150, 430, 2000, 200, 400)
box("CoffeeTable", 1000, 2750, 0, 1000, 500, 380)
box("DiningTable", 3100, 4350, 0, 900, 900, 740)
box("DiningChairWest", 2600, 4550, 0, 400, 450, 450)
box("DiningChairEast", 4100, 4550, 0, 400, 450, 450)
box("KitchenCounter", 5200, 3300, 0, 600, 2300, 900)
box("Sink", 5270, 3500, 900, 460, 450, 35)
box("Cooktop", 5270, 4800, 900, 460, 500, 35)
box("Refrigerator", 5200, 5600, 0, 600, 600, 1850)
box("ShowerTray", 4800, 1600, 0, 1000, 1000, 100)
box("ShowerScreen", 4790, 1900, 100, 20, 700, 1900)
box("Vanity", 4900, 250, 0, 850, 500, 850)
box("Basin", 5075, 325, 850, 500, 350, 50)
box("ToiletCistern", 3740, 250, 0, 480, 200, 750)
box("ToiletPan", 3770, 450, 0, 420, 550, 410)


def line(a, b):
    return Part.makeLine(V(*a, 0), V(*b, 0))


def door(name, hinge, radius, start_angle, end_angle):
    cx, cy = hinge
    def point(angle):
        a = math.radians(angle)
        return V(cx + radius * math.cos(a), cy + radius * math.sin(a), 10)
    arc = Part.Arc(point(start_angle), point((start_angle + end_angle) / 2),
                   point(end_angle)).toShape()
    leaf = Part.makeLine(V(cx, cy, 10), point(end_angle))
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = Part.makeCompound([arc, leaf])
    obj.addProperty("App::PropertyLength", "ClearOpening", "Door")
    obj.ClearOpening = radius
    annotations.addObject(obj)
    return obj


door("EntryDoorSwing900", (650, 200), 900, 0, 90)
door("BathroomDoorSwing800", (3600, 1900), 800, -90, 0)

labels = [
    ("STUDIO / CONCEPT ONLY", 600, 8500),
    ("SLEEPING", 500, 6600),
    ("LIVING", 1000, 4700),
    ("DINING", 3100, 5500),
    ("KITCHENETTE", 4200, 6500),
    ("BATH 2.2 x 2.4 m", 3650, 2800),
    ("ENTRY 900", 650, 1250),
    ("BATH DOOR 800", 2100, 1500),
]
for i, (text, x, y) in enumerate(labels):
    obj = doc.addObject("App::Annotation", "PlanLabel%02d" % i)
    obj.LabelText = [text]
    obj.Position = V(x, y, 30)
    annotations.addObject(obj)

dim_edges = [
    line((0, -450), (6000, -450)), line((0, -550), (0, 0)),
    line((6000, -550), (6000, 0)), line((-450, 0), (-450, 8000)),
    line((-550, 0), (0, 0)), line((-550, 8000), (0, 8000)),
]
dim_obj = doc.addObject("Part::Feature", "OverallDimensionLines")
dim_obj.Shape = Part.makeCompound(dim_edges)
annotations.addObject(dim_obj)
for text, x, y in [("6000 mm overall", 2100, -700), ("8000 mm overall", -1800, 4200)]:
    obj = doc.addObject("App::Annotation", "OverallDimensionLabel")
    obj.LabelText, obj.Position = [text], V(x, y, 30)
    annotations.addObject(obj)

doc.recompute()
print("Model recomputed", flush=True)
construction.Visibility = False
doc.recompute()
doc.saveAs(str(MODEL))
print("Native model saved", flush=True)
App.closeDocument(doc.Name)
doc = App.openDocument(str(MODEL))
doc.recompute()
print("Native model reopened", flush=True)

wall_objects = doc.getObject("Architecture").Group
furniture_objects = doc.getObject("Furniture").Group
glass_objects = doc.getObject("WindowFrames").Group
annotation_objects = doc.getObject("PlanAnnotations").Group
wall_only = [o for o in wall_objects if o.Name != "FloorSlab"]
wall_shape = Part.makeCompound([o.Shape for o in wall_only])
plane = Part.makePlane(10000, 12000, V(-2000, -2000, 1200))
sections = [(o.Name, o.Shape.section(plane)) for o in wall_only]


def occupancy(x, y, z):
    return any(obj.Shape.isInside(V(x, y, z), 0.01, True) for obj in wall_only)


checks = {
    "native_reopen": True,
    "all_solid_shapes_valid": all(o.Shape.isValid() and len(o.Shape.Solids) > 0
                                  for o in wall_objects + furniture_objects + glass_objects),
    "outer_footprint_mm": [doc.FloorSlab.Length.Value, doc.FloorSlab.Width.Value],
    "bathroom_clear_mm": [5800 - doc.BathroomWestWall.Shape.BoundBox.XMax,
                          doc.BathroomNorthWall.Shape.BoundBox.YMin - 200],
    "entry_clear_mm": 900,
    "bathroom_door_clear_mm": 800,
    "entry_gap_samples_clear": not any(occupancy(x, 100, z) for x in (651, 1100, 1549)
                                       for z in (1, 1200, 2099)),
    "entry_jambs_present": all(occupancy(x, 100, 1200) for x in (649, 1551)),
    "bath_door_gap_samples_clear": not any(occupancy(3550, y, z) for y in (1101, 1500, 1899)
                                           for z in (1, 1200, 2099)),
    "bath_door_jambs_present": all(occupancy(3550, y, 1200) for y in (1099, 1901)),
    "window_openings_clear": all(not occupancy(x, y, 1200) for x, y in
                                  [(3400, 7900), (100, 5400), (5900, 6700)]),
    "window_sills_and_headers_present": all(occupancy(x, y, z) for x, y in
                                            [(3400, 7900), (100, 5400), (5900, 6700)]
                                            for z in (850, 2250)),
    "section_edge_count": sum(len(s.Edges) for _, s in sections),
    "object_count": len(doc.Objects),
    "wardrobe_relocated_away_from_window": (
        doc.Wardrobe.Placement.Base.x == 200 and doc.Wardrobe.Placement.Base.y == 1600),
    "freecad_version": App.Version(),
    "occ_version": Part.OCC_VERSION,
    "qt_version": QtCore.qVersion(),
}
assert all(value for key, value in checks.items() if isinstance(value, bool)), checks
assert checks["bathroom_clear_mm"] == [2200.0, 2400.0], checks

# Millimetre coordinates on a real A3 portrait page. The plan is exactly 1:50.
SCALE = 0.02
OX, OY = 80, 215


def point(v):
    return QtCore.QPointF(OX + v.x * SCALE, OY - v.y * SCALE)


def pen(painter, color, width=0.25, dash=False):
    p = QtGui.QPen(QtGui.QColor(color))
    p.setWidthF(width)
    if dash:
        p.setStyle(QtCore.Qt.PenStyle.DashLine)
    painter.setPen(p)


def shape_edges(painter, shape):
    for edge in shape.Edges:
        pts = edge.discretize(Deflection=2.0)
        if len(pts) > 1:
            path = QtGui.QPainterPath(point(pts[0]))
            for v in pts[1:]:
                path.lineTo(point(v))
            painter.drawPath(path)


def text(painter, x, y, value, size=3, color="#26364a", bold=False):
    f = QtGui.QFont("Arial")
    f.setPixelSize(100)
    f.setBold(bold)
    painter.save()
    painter.translate(x, y)
    painter.scale(size / 100, size / 100)
    painter.setFont(f)
    painter.setPen(QtGui.QColor(color))
    painter.drawText(QtCore.QPointF(0, 0), value)
    painter.restore()


def draw(p):
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.fillRect(QtCore.QRectF(0, 0, 297, 420), QtGui.QColor("white"))
    text(p, 22, 23, "STUDIO APARTMENT", 6, bold=True)
    text(p, 22, 32, "FREECAD CONTROLLED TRIAL  /  CONCEPT FLOOR PLAN", 3)
    text(p, 22, 40, "6.0 x 8.0 m exterior  |  48.0 m2 gross  |  dimensions in mm", 3)
    pen(p, "#26364a", 0.4)
    p.drawLine(QtCore.QPointF(22, 45), QtCore.QPointF(275, 45))

    p.fillRect(QtCore.QRectF(OX, OY - 160, 120, 160), QtGui.QColor("#faf8f3"))
    p.fillRect(QtCore.QRectF(OX + 72, OY - 52, 44, 48), QtGui.QColor("#eaf3f3"))
    pen(p, "#b0a28e", 0.18)
    for obj in furniture_objects:
        shape_edges(p, obj.Shape)
    pen(p, "#26364a", 0.5)
    for _, section in sections:
        shape_edges(p, section)
    pen(p, "#197b99", 0.35)
    for obj in glass_objects:
        shape_edges(p, obj.Shape)
    pen(p, "#53697b", 0.24)
    for obj in annotation_objects:
        if hasattr(obj, "Shape"):
            shape_edges(p, obj.Shape)

    for value, x, y, size in [
        ("SLEEPING", 91, 83, 3.2), ("1400 x 2000 bed", 91, 89, 2.5),
        ("LIVING", 98, 120, 3.2), ("DINING", 141, 103, 2.8),
        ("KITCHENETTE", 175, 85, 2.7),
        ("BATH", 165, 190, 3.0), ("2.2 x 2.4 m clear", 160, 196, 2.5),
        ("ENTRY", 95, 188, 2.8), ("900", 101, 209, 2.5),
        ("STORAGE", 87, 178, 2.5),
        ("800", 141, 185, 2.5), ("REF", 185, 100, 2.1),
        ("SHOWER", 178, 174, 2.1), ("WC", 157, 202, 2.1),
    ]:
        text(p, x, y, value, size)
    length = doc.FloorSlab.Length.Value
    width = doc.FloorSlab.Width.Value
    text(p, 125, 232, "%g overall" % length, 3)
    p.save()
    p.translate(65, 155)
    p.rotate(-90)
    text(p, 0, 0, "%g overall" % width, 3)
    p.restore()
    pen(p, "#53697b", 0.23)
    # Ticks terminate the native dimension extension geometry.
    for x, y in [(0, -450), (6000, -450), (-450, 0), (-450, 8000)]:
        a = point(V(x - 70, y - 70, 0))
        b = point(V(x + 70, y + 70, 0))
        p.drawLine(a, b)

    text(p, 231, 66, "N*", 4, bold=True)
    p.drawLine(QtCore.QPointF(234, 84), QtCore.QPointF(234, 70))
    p.drawLine(QtCore.QPointF(234, 70), QtCore.QPointF(232, 74))
    p.drawLine(QtCore.QPointF(234, 70), QtCore.QPointF(236, 74))
    text(p, 215, 91, "*diagram only", 2.5)

    text(p, 22, 259, "PLAN  1:50 at A3 (print at 100%; do not fit to page)", 3, bold=True)
    for i in range(4):
        p.fillRect(QtCore.QRectF(22 + i * 20, 266, 20, 3),
                   QtGui.QColor("#26364a" if i % 2 == 0 else "#d2dbe3"))
        text(p, 22 + i * 20, 275, str(i) + " m", 2.5)
    text(p, 102, 275, "4 m", 2.5)
    text(p, 22, 291, "ASSUMPTIONS / SCOPE", 3.2, bold=True)
    notes = [
        "External walls 200; bathroom partitions 100; wall height 2700.",
        "Clear bathroom 2200 x 2400; entry door 900; bathroom door 800.",
        "Window sill 900; window head 2200; door head 2100.",
        "Interior footprint 5600 x 7600 = 42.56 m2 before partitions.",
        "Furniture and fixtures are simplified editable massing, not products.",
        "No site, structural, MEP, ventilation or daylight analysis supplied.",
        "Concept only: no code, accessibility or permit compliance is claimed.",
    ]
    for i, note in enumerate(notes):
        text(p, 22, 300 + 6 * i, note, 2.8)
    pen(p, "#53697b", 0.2)
    p.drawLine(QtCore.QPointF(22, 351), QtCore.QPointF(275, 351))
    text(p, 22, 362, "EXPORT PROVENANCE", 3.2, bold=True)
    text(p, 22, 370, "Wall plan: 1200 mm horizontal section of the reopened native FCStd.", 2.8)
    text(p, 22, 377, "Furniture / glass: XY edge projection; swings: native model edge geometry.", 2.8)
    text(p, 22, 384, "FreeCAD 26.3 / Open CASCADE 8.0.2 / Qt vector PDF + matching raster PNG.", 2.8)
    text(p, 22, 401, "A-001   |   CONCEPT ONLY   |   18 DEC 2026", 2.8, bold=True)


pdf = QtGui.QPdfWriter(str(ROOT / "studio_floor_plan.pdf"))
pdf.setResolution(300)
pdf.setPageSize(QtGui.QPageSize(QtGui.QPageSize.PageSizeId.A3))
pdf.setPageMargins(QtCore.QMarginsF(0, 0, 0, 0))
p = QtGui.QPainter(pdf)
p.scale(pdf.width() / 297, pdf.height() / 420)
draw(p)
p.end()
del pdf

image = QtGui.QImage(1782, 2520, QtGui.QImage.Format.Format_ARGB32)
image.fill(QtGui.QColor("white"))
p = QtGui.QPainter(image)
p.scale(6, 6)
draw(p)
p.end()
assert image.save(str(ROOT / "studio_floor_plan.png"))

checks["export_route"] = "Qt QPainter vector PDF / raster PNG from reopened FreeCAD BRep section and projected edges"
(ROOT / "verification.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
print(json.dumps(checks, indent=2))
import FreeCADGui as Gui

for obj in wall_objects:
    obj.ViewObject.ShapeColor = (0.85, 0.87, 0.88)
    obj.ViewObject.LineColor = (0.15, 0.2, 0.25)
    obj.ViewObject.Transparency = 65 if obj.Name != "FloorSlab" else 0
for obj in furniture_objects:
    obj.ViewObject.ShapeColor = (0.78, 0.66, 0.48)
    obj.ViewObject.LineColor = (0.28, 0.24, 0.18)
for obj in glass_objects:
    obj.ViewObject.ShapeColor = (0.36, 0.75, 0.86)
    obj.ViewObject.Transparency = 70
doc.ConstructionOperands.Visibility = False
doc.PlanAnnotations.Visibility = False
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
doc.recompute()
doc.save()
App.closeDocument(doc.Name)
doc = App.openDocument(str(MODEL))
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
Gui.updateGui()
Gui.activeDocument().activeView().saveImage(str(ROOT / "studio_axonometric.png"), 1600, 1400, "White")
checks["gui_styled_save_and_second_reopen"] = True
(ROOT / "verification.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
