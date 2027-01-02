import importlib.util
import unittest
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("live_calibration", Path(__file__).with_name("evaluate.py"))
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.k = ("2026-11-02", "a", "b")
        self.r = dict(logged_at="2026-10-25T10:00", kickoff_utc="2026-11-02T15:00Z",
                      train_cutoff="2026-10-21", p_home=".5", p_draw=".25", p_away=".25",
                      model_fp="abc")
        self.fd = dict(FTHG="2", FTAG="1", FTR="H", Div="E0", B365CH="2", B365CD="4", B365CA="4")

    def test_strict_name(self):
        self.assertEqual(ev.key("d", "Nott'm Forest", "B"), ("d", "nott m forest", "b"))
        self.assertNotEqual(ev.key("d", "A", "B"), ev.key("d", "A City", "B"))

    def test_pre_match_only(self):
        for change in (dict(logged_at=self.r["kickoff_utc"]), dict(train_cutoff="2026-10-26"),
                       dict(kickoff_utc="2026-11-03T15:00Z")):
            self.assertEqual(ev.pair(self.k, self.r | change, self.fd), "timing")

    def test_prices_and_vectors(self):
        row = ev.pair(self.k, self.r, self.fd | {"B365CH": "1.90"})
        self.assertAlmostEqual(row["q"].sum(), 1)
        self.assertEqual(ev.pair(self.k, self.r | {"p_home": .4}, self.fd), "vector")
        self.assertIsInstance(ev.pair(self.k, self.r, self.fd | {"B365CD": "", "B365D": 3}), str)

    def test_scores(self):
        p = np.eye(3)
        score, _ = ev.scores(p, np.arange(3))
        self.assertEqual(sum(score.values()), 0)
        self.assertEqual(ev.scores(p[:1], np.array([2]))[0]["rps"], 1)
        np.testing.assert_allclose(ev.temper(p, 1), p)

    def test_no_training_leak(self):
        rows = [dict(day=d) for d in ("2026-10-23", "2026-10-24", "2026-11-01")]
        train, _ = ev.train_before(rows, [dict(logged="2026-10-24")], "2026-11")
        self.assertEqual(train, rows[:1])
        with self.assertRaises(ValueError):
            ev.fit(train)
        self.assertEqual(ev.train_before(rows, [dict(logged="2027-02-01")], "2027-02", True)[1],
                         "2027-01-01")

    def test_fixed_class_and_threshold(self):
        row = ev.pair(self.k, self.r, self.fd)
        row.update(q=np.array([.47, .48, .05]), cal=row["p"])
        g = ev.report([row])["discordant"]
        self.assertEqual(g["n"], 1)
        self.assertEqual(g["market"]["mean"], .47)
        self.assertIsNone(g["engine"]["ci"])
        row.update(q=row["p"])
        self.assertEqual(ev.report([row])["discordant"]["n"], 0)

    def test_paired_blocks(self):
        rows = [{"week": i // 2} for i in range(10)]
        self.assertEqual(ev.interval(rows, np.zeros(10)), [0., 0.])
