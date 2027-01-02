import importlib.util
import unittest
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("explain_disagreement", Path(__file__).with_name("explain.py"))
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)


class DecompositionTests(unittest.TestCase):
    def test_strict_triplet(self):
        odds = {"B365H": 2, "B365D": 4, "B365A": 4, "B365CH": 1.8}
        np.testing.assert_allclose(ex.devig(odds, "B365"), [.5, .25, .25])
        self.assertIsNone(ex.devig(odds, "B365C"))
        self.assertIsNone(ex.devig(odds | {"B365D": "nan"}, "B365"))

    def test_residual_identity(self):
        rows = [dict(p=.6, initial=.5, close=.48, hit=i, week=i) for i in [0, 1]]
        d = ex.decomposition(rows)
        self.assertAlmostEqual(d["existing"] + d["movement"] + d["remainder"], d["bias"])
        self.assertAlmostEqual(d["contrast"], -.08)
        self.assertAlmostEqual(d["contrast_ci"][1], -.08)

    def test_missing_and_threshold(self):
        row = dict(p=.6, close=.57, initial=None, hit=1, week=1)
        self.assertTrue(ex.disagree(row, "close"))
        self.assertFalse(ex.disagree(row, "initial"))
        self.assertEqual(ex.decomposition([row]), {"n": 0})

    def test_frozen_sample(self):
        with self.assertRaises(ValueError):
            ex.analyze([])
