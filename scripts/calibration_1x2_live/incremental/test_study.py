import importlib.util
import unittest
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("incremental", Path(__file__).with_name("study.py"))
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)


class IncrementTests(unittest.TestCase):
    def test_quadratic_identity(self):
        for y in range(3):
            p, a = np.array([.6, .2, .2]), np.array([.2, .3, .5])
            s = st.increment(p, a, y)
            self.assertAlmostEqual(s["delta"], .2 * s["slope"] + .04 * s["curvature"])
            self.assertAlmostEqual(st.increment(a, a, y)["delta"], 0)

    def test_team_information_boundaries(self):
        past = {"a": [dict(day=f"2026-10-{d:02}", difficulty=d, xg_gap=d)
                      for d in range(1, 10)]}
        self.assertEqual(st.lagged(past, "a", "2026-10-05", "2026-10-08"), (3., 3., 7))
        self.assertEqual(st.lagged(past, "a", "2026-10-08", "2026-10-06"), (3., 3., 5))
        self.assertIsNone(st.lagged(past, "a", "2026-10-04", "2026-10-06")[0])

    def test_opponent_strength_precedes_match(self):
        matches = {(f"2026-10-0{i}", "a", "b"):
                   [dict(FTHG="0" if i == 4 else "2", FTAG="1", HxG="1", AxG="1")]
                   for i in range(1, 5)}
        past = st.history(matches)
        self.assertEqual(past["b"][-1]["difficulty"], 3)
        self.assertEqual(past["a"][-1]["difficulty"], 0)
        self.assertIsNone(past["b"][2]["difficulty"])

    def test_never_skip_previous_lineup(self):
        past = {"a": [{"day": "1"}, {"day": "2"}]}
        teams = {("a", "1"): set(range(11)), ("a", "3"): set(range(1, 12))}
        self.assertIsNone(st.changes(past, teams, "a", "3"))
        teams["a", "2"] = set(range(11))
        self.assertEqual(st.changes(past, teams, "a", "3"), 1)

    def test_small_samples_cannot_pass(self):
        rows = [dict(week=i, absent=i % 2, revision=-float(i % 2)) for i in range(12)]
        self.assertFalse(st.contrast(rows, "absent", "revision")["signal"])
        self.assertEqual(st.contrast(rows, "rotation", "revision")["n"], 0)
