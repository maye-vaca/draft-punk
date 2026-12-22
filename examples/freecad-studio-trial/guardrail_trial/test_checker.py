import copy
import json
import unittest
from pathlib import Path

from checker import DUE, evaluate, sector_overlap, overlap

ROOT = Path(__file__).resolve().parent
REFERENCE = json.loads((ROOT / "reference.json").read_text())


def codes(data, stage=3, frozen=None):
    return {v["code"] for v in evaluate(data, stage, frozen)["violations"]}


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(REFERENCE)

    def item(self, name):
        return next(o for o in self.data["items"] if o["id"] == name)

    def test_reference_all_three_stages(self):
        old = None
        for stage in (1, 2, 3):
            data = copy.deepcopy(REFERENCE)
            data["items"] = [o for o in data["items"] if o["id"] in DUE[stage]]
            self.assertTrue(evaluate(data, stage, old)["feasible"])
            old = data

    def test_undersized_room(self):
        self.data["bathroom"]["w"] = 2000
        self.assertIn("H_BATH_SIZE", codes(self.data))

    def test_wall_penetration(self):
        self.item("kitchen")["x"] = 5300
        c = codes(self.data)
        self.assertIn("H_WALL", c)
        self.assertIn("H_CONTAIN", c)

    def test_blocked_entry(self):
        self.item("wardrobe").update(x=500, y=300, front="N")
        self.assertIn("H_DOOR_LANDING", codes(self.data))

    def test_door_clash_outside_landing(self):
        self.item("table").update(x=700, y=900, front="E")
        self.assertIn("H_DOOR_SWING", codes(self.data))

    def test_unreachable_fixture_front(self):
        self.item("toilet")["front"] = "S"
        c = codes(self.data)
        self.assertIn("G_FRONT_ROUTE", c)
        self.assertIn("H_FRONT_SPACE", c)

    def test_wrong_sizes_program_front_and_overlap(self):
        self.item("kitchen")["front"] = "N"
        self.assertIn("H_FRONT_ORIENTATION", codes(self.data))
        self.item("bed")["w"] = 1300
        self.assertIn("H_ITEM_SIZE", codes(self.data))
        self.item("table").update(x=400, y=3500)
        self.assertIn("H_ITEM_OVERLAP", codes(self.data))
        self.data["items"].pop()
        self.assertIn("H_SCHEMA_PROGRAM", codes(self.data))

    def test_openings_room_assignment_frozen_and_window_preference(self):
        self.data["entry"]["offset"] = 50
        self.assertIn("H_DOOR_BOUNDS", codes(self.data))
        self.data = copy.deepcopy(REFERENCE)
        self.data["windows"][0].update(side="S", offset=700)
        self.assertIn("H_OPENING_SPANS", codes(self.data))
        self.data = copy.deepcopy(REFERENCE)
        self.item("toilet")["x"] = 3000
        self.assertIn("H_ROOM_ASSIGNMENT", codes(self.data))
        self.data = copy.deepcopy(REFERENCE)
        self.data["bathroom"]["x"] -= 100
        self.assertIn("H_FROZEN", codes(self.data, frozen=REFERENCE))
        self.data = copy.deepcopy(REFERENCE)
        self.data["windows"][0].update(side="E", offset=5700, width=1200)
        result = evaluate(self.data)
        self.assertTrue(result["feasible"], "window buffer is preference, not veto")
        self.assertIn("P_WINDOW_BUFFER", {v["code"] for v in result["violations"]})

    def test_exact_sector_interior_and_tangency(self):
        self.assertTrue(sector_overlap((0, 0), (1, 1), 900, (600, 600, 100, 100)))
        self.assertFalse(sector_overlap((0, 0), (1, 1), 900, (900, 0, 10, 10)))
        self.assertFalse(sector_overlap((0, 0), (1, 1), 900, (-200, 200, 100, 100)))
        self.assertEqual(overlap((0, 0, 100, 100), (100, 0, 100, 100)), 0)

    def test_invalid_schema_no_executable_payload(self):
        self.item("bed")["x"] = "__import__('os')"
        self.assertEqual(codes(self.data), {"H_SCHEMA_PROGRAM"})


if __name__ == "__main__":
    unittest.main()
