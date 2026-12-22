"""Draw actual reopened FreeCAD section/projection geometry; never invent CAD edges."""
import json
import argparse
import textwrap
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parent
OUT = ROOT/"renders"


def render(path):
    geo = json.loads(path.read_text())
    name, intent = geo["name"], geo["intent"]
    manual = name.startswith("qualification_")
    layout = json.loads((OUT/(name+".layout.json")).read_text())
    check = json.loads((OUT/(name+".check.json")).read_text())
    if not (check["feasible"] and geo["native_reopened"] and geo["native_provenance_reopened"]
            and all(geo["intent_checks"].values())):
        raise ValueError("Drawing requires native-reopened, screen-passing geometry and intent")
    if (OUT/(name+".pdf")).exists() or (OUT/(name+".png")).exists():
        raise FileExistsError("Refusing to overwrite an existing PDF or PNG")
    c = Canvas(str(OUT/(name+".pdf")), pagesize=A3)
    c.setTitle(name+" / local intent + deterministic solver")
    def text(x, y, value, size=9, color="#26364a", bold=False):
        c.setFillColor(HexColor(color))
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x*mm, y*mm, value)
    text(18, 401, "STUDIO "+name.upper().replace("_", " "), 16, bold=True)
    text(18, 391, ("MANUAL INTENT: QUALIFICATION ONLY / NOT LOCAL AI OUTPUT" if manual else
                   "LOCAL AI: DESIGN INTENT / DETERMINISTIC SOLVER: GEOMETRY"), 10, "#25633e", True)
    text(18, 383, "Concept only - no building-code, accessibility or permit approval", 9)
    ox, oy, scale = 66, 197, .02
    c.setFillColor(HexColor("#faf8f3"))
    c.rect(ox*mm, oy*mm, 120*mm, 160*mm, stroke=0, fill=1)
    for group, color, weight in [("FrontClearance", "#87ac9d", .15),
                                 ("Furniture", "#a58b62", .18), ("Architecture", "#26364a", .45),
                                 ("Glazing", "#197b99", .3), ("PlanAnnotations", "#52677b", .25)]:
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(weight*mm)
        c.setDash(1.5*mm, mm) if group == "FrontClearance" else c.setDash()
        for points in geo["groups"][group]:
            if len(points) < 2:
                continue
            p = c.beginPath()
            p.moveTo((ox+points[0][0]*scale)*mm, (oy+points[0][1]*scale)*mm)
            for x, y in points[1:]:
                p.lineTo((ox+x*scale)*mm, (oy+y*scale)*mm)
            c.drawPath(p)
    c.setDash()
    for o in layout["items"]:
        text(ox+(o["x"]+50)*scale, oy+(o["y"]+o["d"]/2)*scale,
             o["id"].upper()+" >"+o["front"], 6)
    text(202, 350, "N (diagram only)", 8)
    text(202, 339, "Dashed green:", 8, "#568b73")
    text(202, 333, "600mm fronts/", 8, "#568b73")
    text(202, 327, "door landings", 8, "#568b73")
    text(ox+45, oy-17, "6000 mm overall", 9)
    c.saveState()
    c.translate((ox-12)*mm, (oy+40)*mm)
    c.rotate(90)
    c.setFont("Helvetica", 9)
    c.drawString(0, 0, "8000 mm overall")
    c.restoreState()
    c.setLineWidth(.2*mm)
    c.setStrokeColor(HexColor("#52677b"))
    for a, b, d, e in [(ox, oy-8, ox+120, oy-8), (ox, oy-10, ox, oy),
                        (ox+120, oy-10, ox+120, oy), (ox-6, oy, ox-6, oy+160),
                        (ox-8, oy, ox, oy), (ox-8, oy+160, ox, oy+160)]:
        c.line(a*mm, b*mm, d*mm, e*mm)
    bath = layout["bathroom"]
    text(18, 165, "BATH CLEAR: %d x %d mm" % (bath["w"]-200, bath["d"]-200), 10, bold=True)
    text(18, 157, "1:50 at A3, print100% | dimensions mm | entry900 / bath800", 9)
    text(18, 145, ("MANUAL CHOICES: bath " if manual else "AI CHOICES: bath ")+intent["bath_corner"]+" / sleep "+intent["sleep_corner"]
         +" / kitchen "+intent["kitchen_side"]+" / windows "+",".join(intent["window_sides"]), 9, bold=True)
    text(18, 137, "RANKING PREFERENCE: "+intent["priority"], 9)
    y = 128
    reason = intent["reason"] if manual else "UNVERIFIED MODEL RATIONALE: "+intent["reason"]
    for line in textwrap.wrap(reason, 105):
        text(18, y, line, 8)
        y -= 4
    text(18, y-5, "Unchanged hard geometry + sampled-route screen: PASS. Hard intent choices: PASS.", 8, "#25633e")
    preferences = [v for v in check["violations"] if v["category"] == "preference"]
    y -= 13
    for v in preferences[:4]:
        text(18, y, "Non-veto preference: "+v["code"]+" / "+",".join(v["ids"]), 8, "#8c5c15")
        y -= 5
    text(18, 64, "Wall lines: saved/reopened FreeCAD section z1200; other lines: native XY projection.", 8)
    text(18, 56, ("Manual qualification intent only. No local inference used for this drawing." if manual else
                  "Local model chose intent only. Coordinates/openings selected by deterministic solver."), 8)
    text(18, 48, "Box-level furniture, no dining chairs/product/MEP/site/egress or professional design review.", 8)
    text(18, 40, "600mm disk routes use a100mm grid; no continuous-path or global-optimum claim.", 8)
    text(18, 24, "22 DEC 2026 / no hidden reference-plan fallback / see solver experiment report", 8)
    c.showPage()
    c.save()
    with pdfium.PdfDocument(OUT/(name+".pdf")) as pdf:
        assert len(pdf) == 1
        actual = pdf[0].get_textpage().get_text_range()
        assert "6000" in actual and "8000" in actual and ("MANUAL INTENT" if manual else "DETERMINISTIC") in actual
        pdf[0].render(scale=2).to_pil().save(OUT/(name+".png"))
    return dict(name=name, pdf_pages=1, actual_pdf_text_checked=True, actual_pdf_rendered=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True, help="New native-export directory")
    args = parser.parse_args()
    OUT = args.directory.resolve()
    if OUT.is_relative_to(ROOT.parent):
        raise ValueError("Regenerate drawings outside the preserved trial example")
    paths = sorted(OUT.glob("*.geometry.json"))
    if not paths:
        raise ValueError("No reopened native geometry in the requested directory")
    if (OUT/"pdf_verification.json").exists():
        raise FileExistsError(OUT/"pdf_verification.json")
    result = dict(scope="Only supplied native geometry files; not full historical replay",
                  records=[render(path) for path in paths])
    (OUT/"pdf_verification.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
