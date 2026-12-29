"""Estimasi posisi access point dari multiple RSSI observations.

Metode:
1. Weighted Nonlinear Least Squares (WLS) - cepat, deterministik
2. Particle Filter - robust terhadap noise non-Gaussian

Keduanya menolak estimasi jika titik ukur < 3 atau hampir segaris
(geometri buruk -> elips ketidakpastian sangat memanjang).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
from scipy.optimize import least_squares

from .distance import distance_from_rssi, PathLossParams


@dataclass
class UncertaintyEllipse:
    """Elips ketidakpastian 1-sigma di sekitar estimasi posisi."""

    center_x: float
    center_y: float
    semi_major: float
    semi_minor: float
    angle_deg: float

    def to_dict(self) -> dict:
        return {
            "center_x": self.center_x,
            "center_y": self.center_y,
            "semi_major": self.semi_major,
            "semi_minor": self.semi_minor,
            "angle_deg": self.angle_deg,
        }


@dataclass
class PositionEstimate:
    """Hasil estimasi posisi AP."""

    x: float
    y: float
    success: bool
    method: str
    residual_rms: float
    uncertainty: UncertaintyEllipse | None
    message: str
    n_observations: int

    def to_dict(self) -> dict:
        return {
            "x": self.x,
            "y": self.y,
            "success": self.success,
            "method": self.method,
            "residual_rms": self.residual_rms,
            "uncertainty": self.uncertainty.to_dict() if self.uncertainty else None,
            "message": self.message,
            "n_observations": self.n_observations,
        }


def _collinearity_score(points: np.ndarray) -> float:
    """Skor 0-1 seberapa segaris (0 = tidak, 1 = perfectly collinear)."""
    if points.shape[0] < 3:
        return 1.0
    centered = points - points.mean(axis=0)
    cov = np.cov(centered.T)
    eigvals = np.linalg.eigvalsh(cov)
    eigvals = np.maximum(eigvals, 1e-12)
    ratio = float(eigvals[0] / eigvals[1])
    return 1.0 - ratio


def _ellipse_from_covariance(cov: np.ndarray, cx: float, cy: float) -> UncertaintyEllipse:
    eigvals, eigvecs = np.linalg.eigh(cov)
    order = np.argsort(eigvals)[::-1]
    eigvals = eigvals[order]
    eigvecs = eigvecs[:, order]
    angle = np.degrees(np.arctan2(eigvecs[1, 0], eigvecs[0, 0]))
    a = float(np.sqrt(max(eigvals[0], 1e-9)))
    b = float(np.sqrt(max(eigvals[1], 1e-9)))
    return UncertaintyEllipse(center_x=cx, center_y=cy, semi_major=a, semi_minor=b, angle_deg=angle)


def estimate_position_wls(
    obs_xy: Sequence[tuple[float, float]],
    rssi: Sequence[float],
    params: PathLossParams,
    min_points: int = 3,
    collinear_threshold: float = 0.05,
) -> PositionEstimate:
    """Weighted nonlinear least-squares multilateration."""
    n = len(obs_xy)
    if n != len(rssi):
        raise ValueError("obs_xy dan rssi harus sama panjang")
    if n < min_points:
        return PositionEstimate(
            x=0.0, y=0.0, success=False, method="wls",
            residual_rms=float("inf"), uncertainty=None,
            message=f"Titik ukur kurang ({n} < {min_points})",
            n_observations=n,
        )

    pts = np.asarray(obs_xy, dtype=float)
    r = np.asarray(rssi, dtype=float)
    d_meas = np.array([
        distance_from_rssi(ri, params.rssi_1m, params.n, params.wall_db)
        for ri in r
    ])

    collin = _collinearity_score(pts)
    if collin > (1.0 - collinear_threshold):
        return PositionEstimate(
            x=0.0, y=0.0, success=False, method="wls",
            residual_rms=float("inf"), uncertainty=None,
            message=f"Geometri buruk (titik hampir segaris, skor={collin:.3f})",
            n_observations=n,
        )

    weights = 1.0 / np.maximum(d_meas, 0.5) ** 2
    wsum = weights.sum()
    x0 = float(np.sum(pts[:, 0] * weights) / wsum)
    y0 = float(np.sum(pts[:, 1] * weights) / wsum)

    def residuals(xy: np.ndarray) -> np.ndarray:
        dx = pts[:, 0] - xy[0]
        dy = pts[:, 1] - xy[1]
        d_pred = np.sqrt(dx ** 2 + dy ** 2)
        return (d_pred - d_meas) * np.sqrt(weights)

    result = least_squares(residuals, x0=[x0, y0], method="lm", max_nfev=200)
    x_est, y_est = float(result.x[0]), float(result.x[1])
    res = residuals(result.x)
    rms = float(np.sqrt(np.mean(res ** 2)))

    try:
        J = result.jac
        jtj = J.T @ J
        cov = np.linalg.pinv(jtj) * (rms ** 2 + 1e-6)
        ellipse = _ellipse_from_covariance(cov, x_est, y_est)
    except Exception:
        ellipse = UncertaintyEllipse(x_est, y_est, rms * 2, rms, 0.0)

    return PositionEstimate(
        x=x_est, y=y_est, success=True, method="wls",
        residual_rms=rms, uncertainty=ellipse,
        message="OK",
        n_observations=n,
    )


def estimate_position_particle(
    obs_xy: Sequence[tuple[float, float]],
    rssi: Sequence[float],
    params: PathLossParams,
    n_particles: int = 800,
    min_points: int = 3,
    collinear_threshold: float = 0.05,
    seed: int | None = 42,
) -> PositionEstimate:
    """Particle filter (SIR) untuk estimasi posisi 2-D."""
    n = len(obs_xy)
    if n != len(rssi):
        raise ValueError("obs_xy dan rssi harus sama panjang")
    if n < min_points:
        return PositionEstimate(
            x=0.0, y=0.0, success=False, method="particle",
            residual_rms=float("inf"), uncertainty=None,
            message=f"Titik ukur kurang ({n} < {min_points})",
            n_observations=n,
        )

    pts = np.asarray(obs_xy, dtype=float)
    r = np.asarray(rssi, dtype=float)
    d_meas = np.array([
        distance_from_rssi(ri, params.rssi_1m, params.n, params.wall_db)
        for ri in r
    ])

    collin = _collinearity_score(pts)
    if collin > (1.0 - collinear_threshold):
        return PositionEstimate(
            x=0.0, y=0.0, success=False, method="particle",
            residual_rms=float("inf"), uncertainty=None,
            message=f"Geometri buruk (titik hampir segaris, skor={collin:.3f})",
            n_observations=n,
        )

    rng = np.random.default_rng(seed)
    margin = max(float(np.max(d_meas)) * 1.5, 10.0)
    xmin, xmax = pts[:, 0].min() - margin, pts[:, 0].max() + margin
    ymin, ymax = pts[:, 1].min() - margin, pts[:, 1].max() + margin

    particles = np.column_stack([
        rng.uniform(xmin, xmax, n_particles),
        rng.uniform(ymin, ymax, n_particles),
    ])

    sigma = np.maximum(d_meas * 0.25, 1.5)
    log_w = np.zeros(n_particles)
    for i in range(n):
        dx = particles[:, 0] - pts[i, 0]
        dy = particles[:, 1] - pts[i, 1]
        d_pred = np.sqrt(dx ** 2 + dy ** 2)
        log_w += -0.5 * ((d_pred - d_meas[i]) / sigma[i]) ** 2

    log_w -= log_w.max()
    w = np.exp(log_w)
    w_sum = w.sum()
    if w_sum < 1e-30:
        return PositionEstimate(
            x=0.0, y=0.0, success=False, method="particle",
            residual_rms=float("inf"), uncertainty=None,
            message="Semua partikel likelihood ~0",
            n_observations=n,
        )
    w /= w_sum

    mean = np.average(particles, axis=0, weights=w)
    cov = np.cov(particles.T, aweights=w)

    dx = pts[:, 0] - mean[0]
    dy = pts[:, 1] - mean[1]
    d_pred = np.sqrt(dx ** 2 + dy ** 2)
    rms = float(np.sqrt(np.mean((d_pred - d_meas) ** 2)))

    ellipse = _ellipse_from_covariance(cov, float(mean[0]), float(mean[1]))

    return PositionEstimate(
        x=float(mean[0]), y=float(mean[1]), success=True, method="particle",
        residual_rms=rms, uncertainty=ellipse,
        message="OK",
        n_observations=n,
    )
