"""Mundialytics Betting Engine.

A research framework for football prediction, statistical simulation, player props and optional paper-value analysis.
It is intentionally conservative: no live betting is performed by default.
"""

import warnings

__version__ = "0.50.0"

# Several PoissonRegressor models are fitted on DataFrames and predicted on
# plain arrays, so sklearn warns on every predict call:
# 10,000+ lines in a daily run, burying the errors that matter. Only this one
# message is silenced; every other warning still shows.
warnings.filterwarnings(
    "ignore",
    message="X does not have valid feature names",
    category=UserWarning,
)
