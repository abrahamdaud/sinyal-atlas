"""Unit tests for AP positioning estimators."""

import math
import pytest
import numpy as np

from core.distance import PathLossParams, rssi_from_distance
from core.positioning import (
    estimate_position_wls,
    estimate_position_particle,
    _collinearity_score,
)


def _make_obs(true_xy, n=12, radius=8.0, noise=0.0, seed=0):
    """Generate observation points in a circle around true AP."""
    rng = np.random.default_rng(seed)
    angles = np.linspace(0, 2 * math.pi, n, endpoint=False)
    pts = []
    rssis = []
    params = PathLossParams(rssi_1m=-40.0, n=2.5)
    for a in angles:
        r = radius + rng.normal(0, 0.3)
        x = true_xy[0] + r * math.cos(a)
        y = true_xy[1] + r * math.sin(a)
        dist = math.hypot(x - true_xy[0], y - true_xy[1])
        rssi = rssi_from_distance(dist, params.rssi_1m, params.n) + rng.normal(0, noise)
        pts.append((x, y))
        rssis.append(rssi)
    return pts, rssis, params


def test_wls_recovers_position():
    true = (10.0, 15.0)
    pts, rssis, params = _make_obs(true, n=10, noise=1.0, seed=7)
    est = estimate_position_wls(pts, rssis, params)
    assert est.success
    err = math.hypot(est.x - true[0], est.y - true[1])
    assert err < 2.5


def test_particle_recovers_position():
    true = (10.0, 15.0)
    pts, rssis, params = _make_obs(true, n=12, noise=2.0, seed=11)
    est = estimate_position_particle(pts, rssis, params, n_particles=600, seed=11)
    assert est.success
    err = math.hypot(est.x - true[0], est.y - true[1])
    assert err < 3.5


def test_rejects_too_few_points():
    params = PathLossParams(-40, 2.5)
    est = estimate_position_wls([(0, 0), (1, 1)], [-50, -55], params)
    assert not est.success
    assert "kurang" in est.message.lower()


def test_rejects_collinear():
    params = PathLossParams(-40, 2.5)
    pts = [(0, 0), (5, 0), (10, 0), (15, 0)]
    rssis = [-50, -55, -60, -65]
    est = estimate_position_wls(pts, rssis, params)
    assert not est.success
    assert "segaris" in est.message.lower() or "geometri" in est.message.lower()


def test_collinearity_score_line():
    pts = np.array([[0, 0], [1, 0], [2, 0], [3, 0]], dtype=float)
    score = _collinearity_score(pts)
    assert score > 0.99


def test_collinearity_score_spread():
    pts = np.array([[0, 0], [1, 0], [0, 1], [1, 1]], dtype=float)
    score = _collinearity_score(pts)
    assert score < 0.2


def test_uncertainty_ellipse_present():
    true = (5.0, 5.0)
    pts, rssis, params = _make_obs(true, n=8, noise=1.5, seed=3)
    est = estimate_position_wls(pts, rssis, params)
    assert est.success
    assert est.uncertainty is not None
    assert est.uncertainty.semi_major > 0
