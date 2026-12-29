"""Generate synthetic RSSI from known geometry + noise."""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np

from core.distance import rssi_from_distance


def generate_rssi(
    distance_m: float,
    rssi_1m: float = -40.0,
    n: float = 2.7,
    wall_db: float = 0.0,
    noise_std: float = 3.0,
    rng: np.random.Generator | None = None,
) -> float:
    """RSSI sintetis = model path-loss + Gaussian noise."""
    base = rssi_from_distance(distance_m, rssi_1m, n, wall_db)
    if rng is None:
        rng = np.random.default_rng()
    return float(base + rng.normal(0.0, noise_std))


def generate_rssi_batch(
    distances_m: Sequence[float],
    rssi_1m: float = -40.0,
    n: float = 2.7,
    wall_db: float = 0.0,
    noise_std: float = 3.0,
    seed: int | None = None,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.array([
        generate_rssi(d, rssi_1m, n, wall_db, noise_std, rng)
        for d in distances_m
    ])
