"""Path-loss model and distance estimation.

Model log-distance:
    RSSI(d) = RSSI_1m - 10 * n * log10(d) - A_wall
    d = 10 ** ((RSSI_1m - RSSI) / (10 * n))

Kalibrasi RSSI_1m dan n dilakukan dengan regresi linier
dari titik-titik berjarak diketahui (least squares).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class PathLossParams:
    """Parameter model path-loss yang sudah dikalibrasi."""

    rssi_1m: float
    n: float
    wall_db: float = 0.0

    def to_dict(self) -> dict:
        return {
            "rssi_1m": self.rssi_1m,
            "path_loss_exponent": self.n,
            "wall_attenuation_db": self.wall_db,
        }


def distance_from_rssi(
    rssi: float,
    rssi_1m: float = -40.0,
    n: float = 2.5,
    wall_db: float = 0.0,
) -> float:
    """Hitung jarak (meter) dari RSSI menggunakan model log-distance.

    Model: RSSI = RSSI_1m - 10*n*log10(d) - wall_db
    => d = 10 ** ((RSSI_1m - wall_db - RSSI) / (10*n))

    Args:
        rssi: kekuatan sinyal terukur (dBm), sudah termasuk efek tembok
        rssi_1m: RSSI pada jarak 1 meter tanpa tembok (dBm)
        n: path-loss exponent (bebas ruang ~2, indoor 2-4)
        wall_db: redaman tambahan tembok yang diasumsikan (dB)

    Returns:
        Jarak dalam meter (>= 0.01)
    """
    # Jika wall_db diketahui, "koreksi" RSSI terukur (yang sudah melemah)
    # dengan menambah wall_db agar estimasi jarak tidak over-estimate.
    effective_rssi = rssi + wall_db
    exponent = (rssi_1m - effective_rssi) / (10.0 * n)
    if exponent < 0:
        return 0.01
    d = 10.0 ** exponent
    return max(d, 0.01)


def rssi_from_distance(
    distance_m: float,
    rssi_1m: float = -40.0,
    n: float = 2.5,
    wall_db: float = 0.0,
) -> float:
    """Hitung RSSI yang diharapkan pada jarak tertentu."""
    d = max(distance_m, 0.01)
    return rssi_1m - 10.0 * n * math.log10(d) - wall_db


def apply_wall_attenuation(
    rssi: float,
    num_walls: int,
    attenuation_per_wall_db: float = 5.0,
) -> float:
    """Kurangi RSSI sebesar redaman tembok (untuk prediksi)."""
    return rssi - num_walls * attenuation_per_wall_db


def calibrate_path_loss(
    distances_m: Sequence[float],
    rssi_values: Sequence[float],
    wall_db: float = 0.0,
) -> PathLossParams:
    """Kalibrasi RSSI_1m dan n dari pasangan (jarak, RSSI) yang diketahui.

    Model: RSSI = RSSI_1m - 10*n*log10(d) - wall_db
    Dilakukan regresi linier: y = a + b * x
    di mana x = log10(d), y = RSSI + wall_db
    a = RSSI_1m, b = -10*n

    Args:
        distances_m: list jarak (meter), harus > 0
        rssi_values: list RSSI (dBm) pada jarak tersebut
        wall_db: redaman tembok yang sudah diketahui (opsional)

    Returns:
        PathLossParams hasil least-squares

    Raises:
        ValueError: jika data kurang dari 2 titik atau invalid
    """
    if len(distances_m) != len(rssi_values):
        raise ValueError("distances_m dan rssi_values harus sama panjang")
    if len(distances_m) < 2:
        raise ValueError("Minimal 2 titik kalibrasi diperlukan")

    d = np.asarray(distances_m, dtype=float)
    r = np.asarray(rssi_values, dtype=float)
    if np.any(d <= 0):
        raise ValueError("Semua jarak harus > 0")

    x = np.log10(d)
    y = r + wall_db

    # Least squares: y = a + b*x
    A = np.vstack([np.ones_like(x), x]).T
    coef, residuals, rank, _ = np.linalg.lstsq(A, y, rcond=None)
    if rank < 2:
        raise ValueError("Titik kalibrasi terlalu kolinier / tidak cukup informasi")

    rssi_1m = float(coef[0])
    n = float(-coef[1] / 10.0)

    # Batasi n ke rentang fisik yang masuk akal
    n = max(1.5, min(n, 6.0))
    return PathLossParams(rssi_1m=rssi_1m, n=n, wall_db=wall_db)


def path_loss_error_metrics(
    distances_m: Sequence[float],
    rssi_values: Sequence[float],
    params: PathLossParams,
) -> dict:
    """Hitung error prediksi jarak (median, mean, max) setelah kalibrasi."""
    pred = [
        distance_from_rssi(r, params.rssi_1m, params.n, params.wall_db)
        for r in rssi_values
    ]
    errors = np.abs(np.asarray(pred) - np.asarray(distances_m))
    return {
        "median_error_m": float(np.median(errors)),
        "mean_error_m": float(np.mean(errors)),
        "max_error_m": float(np.max(errors)),
        "rmse_m": float(np.sqrt(np.mean(errors ** 2))),
        "n_points": len(distances_m),
    }
