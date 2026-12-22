import copy
import json
import unittest
from pathlib import Path

from placement import (evaluate, intent_check, legal_static, partial_route, rect,
                       solve, static_context, validate_intent, compatible)

ROOT = Path(__file__).resolve().parent
INTENT = json.loads((ROOT/"qualification_intent.json").read_text())


class PlacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.solution = solve(INTENT)
        if cls.solution["layout"] is None:
            raise AssertionError(cls.solution["stats"])

    def test_complete_solution_passes_unchanged_screen(self):
        data = self.solution["layout"]
        self.assertTrue(evaluate(data)["feasible"])
        self.assertTrue(all(intent_check(data, INTENT).values()))
        self.assertEqual(len(data["items"]), 9)

    def test_deterministic_and_changed_intent_is_real_geometry(self):
        repeated = solve(INTENT)
        self.assertEqual(repeated["layout"], self.solution["layout"])
        other = dict(INTENT, bath_corner="NW", sleep_corner="SE", kitchen_side="W")
        result = solve(other)
        self.assertIsNotNone(result["layout"], result["stats"])
        self.assertTrue(all(intent_check(result["layout"], other).values()))
        self.assertNotEqual(rect(result["layout"]["bathroom"]), rect(self.solution["layout"]["bathroom"]))
        self.assertNotEqual(result["layout"]["items"], self.solution["layout"]["items"])

    def test_other_two_bath_corners(self):
        for bath, sleep, kitchen in (("SW", "NE", "W"), ("NE", "SW", "E")):
            with self.subTest(bath=bath):
                intent = dict(INTENT, bath_corner=bath, sleep_corner=sleep, kitchen_side=kitchen)
                result = solve(intent)
                self.assertIsNotNone(result["layout"], result["stats"])
                self.assertTrue(evaluate(result["layout"])["feasible"])
                self.assertTrue(all(intent_check(result["layout"], intent).values()))

    def test_invalid_or_executable_intent_is_rejected(self):
        for intent in (dict(INTENT, bath_corner=INTENT["sleep_corner"]),
                       dict(INTENT, kitchen_side="__import__('os')"),
                       dict(INTENT, window_sides=["N", "N"]),
                       dict(INTENT, coordinates=[1, 2])):
            with self.assertRaises(ValueError):
                validate_intent(intent)

    def test_budget_stops_without_success_fallback(self):
        result = solve(INTENT, max_nodes=0)
        self.assertIsNone(result["layout"])
        self.assertIsNone(result["check"])
        self.assertEqual(result["stats"]["stop"], "bounded_search_limit")

    def test_wall_penetration_and_front_blocker_rejected(self):
        data = self.solution["layout"]
        context = static_context(data)
        kitchen = copy.deepcopy(next(o for o in data["items"] if o["id"] == "kitchen"))
        kitchen["x"] = 0
        self.assertFalse(legal_static(kitchen, data, context))
        a = dict(id="table", x=2000, y=3000, w=900, d=900, front="N")
        b = dict(id="fridge", x=2100, y=4000, w=600, d=600, front="E")
        self.assertFalse(compatible(a, b), "disjoint bodies still conflict with working front")

    def test_partial_route_agrees_on_complete_good_and_blocked_entry(self):
        data = self.solution["layout"]
        context = static_context(data)
        items = {o["id"]: o for o in data["items"]}
        self.assertTrue(partial_route(data, items, context))
        blocked = copy.deepcopy(data)
        table = next(o for o in blocked["items"] if o["id"] == "table")
        table.update(x=blocked["entry"]["offset"], y=200)
        self.assertFalse(partial_route(blocked, {o["id"]: o for o in blocked["items"]}, context))
        self.assertFalse(evaluate(blocked)["feasible"])


if __name__ == "__main__":
    unittest.main()
