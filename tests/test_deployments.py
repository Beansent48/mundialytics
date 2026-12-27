"""The list of model changes the live evaluation and the drift report group by."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mundialytics.serving.deployments import (  # noqa: E402
    DEPLOYMENTS, LAST_ENGINE_PARAMS, deployment_index, engine_params_hash)
from mundialytics.statistical_core.prediction_engine import DEPLOYED_CLUB_ENGINE_KWARGS  # noqa: E402


def test_the_last_deployment_describes_the_engine_we_serve():
    assert engine_params_hash(DEPLOYED_CLUB_ENGINE_KWARGS) == LAST_ENGINE_PARAMS, (
        "The engine's parameters changed: add a line to DEPLOYMENTS in "
        "serving/deployments.py and update LAST_ENGINE_PARAMS, or the live "
        "evaluation will mix two models.")


def test_deployments_are_in_order():
    starts = [s for s, _ in DEPLOYMENTS]
    assert starts == sorted(starts)


def test_a_fingerprint_belongs_to_the_model_that_first_logged_it():
    """It keeps logging after the next deployment only because its rows are
    rewritten; no fingerprint at all is the oldest model."""
    log = pd.DataFrame({"model_fp": ["a", "a", "b", None],
                        "logged_at": ["2026-10-01T00:00", "2026-12-20T00:00", "2026-12-01T00:00", "2026-12-01T00:00"]})
    assert deployment_index(pd.Series(["a", "b", None]), log).tolist() == [0, len(DEPLOYMENTS) - 1, 0]
