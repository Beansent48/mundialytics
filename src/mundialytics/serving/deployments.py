"""Changes of MODEL, as opposed to refits.

`model_fp` changes on every refit because the training data is part of it, so
judging "the newest fingerprint" means judging a week of matches at a time.
These are the changes of code or parameters behind what we publish. Each
fingerprint belongs to the deployment in force when it first logged a prediction.

Add a line here whenever `DEPLOYED_CLUB_ENGINE_KWARGS` or a served market model
changes. `tests/test_deployments.py` fails when the engine's parameters move and
nobody did.
"""
from __future__ import annotations

import hashlib
import json

import pandas as pd

DEPLOYMENTS = [
    ("", "motor anterior al nivel de goles externo"),
    ("2026-10-19T09:52", "nivel de goles externo + afilado (v0.63.0)"),
    ("2026-11-28T23:59", "peso de la tasa de xG 0.60 -> 0.70 (v0.75.0)"),
]
# The engine parameters of the last line above; see `engine_params_hash`.
LAST_ENGINE_PARAMS = "2f8c942c6dd4"


def engine_params_hash(kwargs: dict) -> str:
    return hashlib.sha256(json.dumps(kwargs, sort_keys=True, default=str).encode()).hexdigest()[:12]


def deployment_index(model_fp: pd.Series, log: pd.DataFrame) -> pd.Series:
    """Index into DEPLOYMENTS for every fingerprint in `model_fp`.

    Rows without one predate the fingerprint, so they are the oldest.
    """
    first = log.dropna(subset=["model_fp"]).groupby("model_fp")["logged_at"].min().astype(str)
    seen = model_fp.map(first).fillna("").astype(str)
    out = pd.Series(0, index=model_fp.index)
    for i, (start, _) in enumerate(DEPLOYMENTS):
        out[seen >= start] = i
    return out
