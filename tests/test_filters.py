"""Unit tests for signal filters."""

import numpy as np
import pytest

from core.filters import median_filter, kalman_1d, filter_rssi_series, Kalman1D


def test_median_removes_spike():
    data = [ -50, -51, -50, -20, -51, -50 ]  # spike -20
    out = median_filter(data, window=3)
    assert out[3] < -40  # spike suppressed


def test_median_preserves_length():
    data = list(range(20))
    out = median_filter(data, window=5)
    assert len(out) == 20


def test_kalman_smooths():
    rng = np.random.default_rng(1)
    true = -55.0
    noisy = true + rng.normal(0, 4, 40)
    smooth = kalman_1d(noisy, process_var=0.5, measure_var=16.0)
    assert np.std(smooth) < np.std(noisy)
    assert abs(smooth[-1] - true) < 3.0


def test_kalman_class_reset():
    kf = Kalman1D()
    kf.update(-50)
    kf.reset()
    assert kf.x is None


def test_pipeline():
    data = [-50, -48, -70, -49, -51, -50, -52]
    out = filter_rssi_series(data, median_window=3)
    assert len(out) == len(data)
    assert out[2] > -65  # spike attenuated
