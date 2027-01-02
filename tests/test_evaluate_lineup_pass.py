"""The lineup pass is graded apart by how many regulars were missing."""
import numpy as np
import pandas as pd

from scripts.evaluate_lineup_pass import by_absence, margin, slope


def test_groups_split_on_the_missing_share_and_drop_unknown_lineups():
    d = pd.DataFrame({"missing": [0.0, 0.0, 0.15, 0.16, 0.5, np.nan],
                      "delta": [0.01, -0.01, 0.02, -0.02, -0.04, 9.0]})
    got = {name: (n, round(mean, 4)) for name, n, mean, _ in by_absence(d)}
    assert got == {"nobody missing": (2, 0.0), "up to 0.15": (1, 0.02), "over 0.15": (2, -0.03)}


def test_margin_is_the_95_percent_half_width():
    x = pd.Series([0.0, 1.0] * 50)
    assert np.isclose(margin(x), 1.96 * x.std(ddof=1) / 10)


def test_slope_recovers_the_change_per_unit_missing_and_ignores_unknown_lineups():
    x = np.linspace(0, 1, 40)
    d = pd.DataFrame({"missing": [*x, np.nan], "delta": [*(0.01 - 0.07 * x), 9.0]})
    assert np.allclose(slope(d, draws=200), -0.07)
