"""Unit tests for path-loss / distance module."""

import math
import pytest
import numpy as np

from core.distance import (
    distance_from_rssi,
    rssi_from_distance,
    calibrate_path_loss,
    path_loss_error_metrics,
    PathLossParams,
)


def test_distance_at_1m():
    d = distance_from_rssi(-40.0, rssi_1m=-40.0, n=2.5)
    assert d == pytest.approx(1.0, rel=1e-6)


def test_roundtrip_rssi_distance():
    for d in [1.0, 2.0, 5.0, 10.0, 20.0]:
        rssi = rssi_from_distance(d, rssi_1m=-42.0, n=2.8)
        d2 = distance_from_rssi(rssi, rssi_1m=-42.0, n=2.8)
        assert d2 == pytest.approx(d, rel=1e-6)


def test_further_weaker():
    r1 = rssi_from_distance(5.0)
    r2 = rssi_from_distance(15.0)
    assert r2 < r1


def test_calibrate_recovers_params():
    true = PathLossParams(rssi_1m=-45.0, n=3.0)
    distances = [1.5, 3.0, 5.0, 8.0, 12.0, 18.0]
    rssis = [rssi_from_distance(d, true.rssi_1m, true.n) for d in distances]
    est = calibrate_path_loss(distances, rssis)
    assert est.rssi_1m == pytest.approx(true.rssi_1m, abs=0.5)
    assert est.n == pytest.approx(true.n, abs=0.15)


def test_calibrate_with_noise():
    rng = np.random.default_rng(0)
    true = PathLossParams(rssi_1m=-40.0, n=2.5)
    distances = np.linspace(1.0, 20.0, 15)
    rssis = [
        rssi_from_distance(d, true.rssi_1m, true.n) + rng.normal(0, 1.5)
        for d in distances
    ]
    est = calibrate_path_loss(distances, rssis)
    metrics = path_loss_error_metrics(distances, rssis, est)
    assert metrics["median_error_m"] < 3.0
    assert 1.8 < est.n < 4.0


def test_calibrate_rejects_too_few():
    with pytest.raises(ValueError):
        calibrate_path_loss([1.0], [-40.0])


def test_wall_correction_decreases_distance():
    # wall_db mengoreksi RSSI yang sudah melemah -> jarak estimasi lebih kecil
    d0 = distance_from_rssi(-60.0, wall_db=0.0)
    d1 = distance_from_rssi(-60.0, wall_db=10.0)
    assert d1 < d0
