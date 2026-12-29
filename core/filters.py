"""Signal cleaning: median filter and 1-D Kalman filter for RSSI time series."""

from __future__ import annotations

from typing import Sequence

import numpy as np


def median_filter(values: Sequence[float], window: int = 5) -> np.ndarray:
    """Median filter 1-D.

    Args:
        values: deret RSSI (atau kuantitas lain)
        window: ukuran jendela (ganjil direkomendasikan)

    Returns:
        Array hasil filter, panjang sama dengan input.
    """
    if window < 1:
        raise ValueError("window harus >= 1")
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return arr
    half = window // 2
    out = np.empty_like(arr)
    for i in range(arr.size):
        lo = max(0, i - half)
        hi = min(arr.size, i + half + 1)
        out[i] = np.median(arr[lo:hi])
    return out


class Kalman1D:
    """Filter Kalman 1-D sederhana untuk RSSI (model random-walk).

    State: x (nilai RSSI yang diestimasi)
    Process: x_k = x_{k-1} + w,  w ~ N(0, q)
    Measurement: z_k = x_k + v,  v ~ N(0, r)
    """

    def __init__(self, process_var: float = 1.0, measure_var: float = 4.0, initial: float | None = None):
        self.q = process_var
        self.r = measure_var
        self.x = initial
        self.p = 10.0  # initial uncertainty

    def update(self, measurement: float) -> float:
        if self.x is None:
            self.x = measurement
            self.p = self.r
            return self.x
        # Predict
        p_pred = self.p + self.q
        # Update
        k = p_pred / (p_pred + self.r)
        self.x = self.x + k * (measurement - self.x)
        self.p = (1.0 - k) * p_pred
        return self.x

    def reset(self, initial: float | None = None) -> None:
        self.x = initial
        self.p = 10.0


def kalman_1d(
    values: Sequence[float],
    process_var: float = 1.0,
    measure_var: float = 4.0,
) -> np.ndarray:
    """Terapkan Kalman 1-D ke seluruh deret."""
    kf = Kalman1D(process_var=process_var, measure_var=measure_var)
    out = np.empty(len(values), dtype=float)
    for i, v in enumerate(values):
        out[i] = kf.update(float(v))
    return out


def filter_rssi_series(
    values: Sequence[float],
    median_window: int = 5,
    process_var: float = 1.0,
    measure_var: float = 4.0,
) -> np.ndarray:
    """Pipeline pembersihan: median filter lalu Kalman."""
    if len(values) == 0:
        return np.array([])
    med = median_filter(values, window=median_window)
    return kalman_1d(med, process_var=process_var, measure_var=measure_var)
