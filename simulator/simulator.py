"""Survey simulator: generate synthetic observation points around known APs."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Sequence

import numpy as np

from core.distance import PathLossParams, distance_from_rssi
from core.positioning import estimate_position_wls, estimate_position_particle
from .path_loss import generate_rssi


@dataclass
class AccessPoint:
    x: float
    y: float
    ssid: str
    bssid: str
    channel: int
    band: str
    security: str
    tx_power_dbm: float = 20.0


@dataclass
class SimulationConfig:
    true_params: PathLossParams = field(
        default_factory=lambda: PathLossParams(rssi_1m=-42.0, n=2.8, wall_db=0.0)
    )
    noise_std: float = 3.5
    n_survey_points: int = 25
    area_size_m: float = 30.0
    seed: int = 42
    salt: str = "sinyal-atlas-demo-salt-v1"


def _hmac_hex(value: str, salt: str) -> str:
    return hmac.new(salt.encode(), value.encode(), hashlib.sha256).hexdigest()


class SurveySimulator:
    """Generate synthetic survey + evaluate positioning error against ground truth."""

    def __init__(self, config: SimulationConfig | None = None):
        self.cfg = config or SimulationConfig()
        self.rng = np.random.default_rng(self.cfg.seed)
        self.aps: list[AccessPoint] = []

    def add_ap(self, ap: AccessPoint) -> None:
        self.aps.append(ap)

    def default_scenario(self) -> None:
        self.aps = [
            AccessPoint(
                x=8.0, y=12.0, ssid="Kantor-Lantai1",
                bssid="aa:bb:cc:11:22:33", channel=6, band="2.4",
                security="WPA2",
            ),
            AccessPoint(
                x=22.0, y=18.0, ssid="Kantor-Lantai1-5G",
                bssid="aa:bb:cc:44:55:66", channel=36, band="5",
                security="WPA2/WPA3",
            ),
            AccessPoint(
                x=5.0, y=25.0, ssid="Guest-Open",
                bssid="aa:bb:cc:77:88:99", channel=11, band="2.4",
                security="Open",
            ),
        ]

    def generate_survey_points(self) -> np.ndarray:
        margin = 1.0
        s = self.cfg.area_size_m
        pts = self.rng.uniform(margin, s - margin, size=(self.cfg.n_survey_points, 2))
        return pts

    def simulate_observations(self, points: np.ndarray | None = None) -> dict:
        if not self.aps:
            self.default_scenario()
        if points is None:
            points = self.generate_survey_points()

        p = self.cfg.true_params
        observations = []
        t0 = datetime.now(timezone.utc)

        for i, (x, y) in enumerate(points):
            nets = []
            for ap in self.aps:
                dist = math.hypot(x - ap.x, y - ap.y)
                rssi = generate_rssi(
                    dist, p.rssi_1m, p.n, p.wall_db,
                    self.cfg.noise_std, self.rng,
                )
                if rssi < -95:
                    continue
                nets.append({
                    "bssid_hmac": _hmac_hex(ap.bssid, self.cfg.salt),
                    "ssid_hmac": _hmac_hex(ap.ssid, self.cfg.salt),
                    "rssi": round(rssi, 1),
                    "rssi_estimated": False,
                    "channel": ap.channel,
                    "freq_mhz": 2412 + (ap.channel - 1) * 5 if ap.band == "2.4" else 5180 + (ap.channel - 36) * 5,
                    "band": ap.band,
                    "security": ap.security,
                    "vendor_oui": ap.bssid[:8].upper().replace(":", ""),
                })
            if not nets:
                continue
            observations.append({
                "t": (t0 + timedelta(seconds=i * 3)).isoformat(),
                "lat": -6.200000 + y * 0.00001,
                "lon": 106.816666 + x * 0.00001,
                "accuracy_m": 5.0,
                "floor_x": round(float(x), 2),
                "floor_y": round(float(y), 2),
                "networks": nets,
            })

        record = {
            "schema_version": "1.0.0",
            "device": {
                "platform": "simulator",
                "collector_version": "0.1.0",
                "model": "SurveySimulator",
            },
            "timestamp": t0.isoformat(),
            "session_id": str(uuid.uuid4()),
            "location_mode": "floorplan",
            "floorplan_id": "demo-30x30",
            "calibration": p.to_dict(),
            "observations": observations,
            "aggregate_stats": {
                "unique_networks": len(self.aps),
                "channel_occupancy": {},
                "security_counts": {},
            },
        }

        ch_occ: dict[str, int] = {}
        sec_c: dict[str, int] = {}
        for obs in observations:
            for net in obs["networks"]:
                ch = str(net["channel"])
                ch_occ[ch] = ch_occ.get(ch, 0) + 1
                sec = net["security"]
                sec_c[sec] = sec_c.get(sec, 0) + 1
        record["aggregate_stats"]["channel_occupancy"] = ch_occ
        record["aggregate_stats"]["security_counts"] = sec_c

        return record

    def evaluate_positioning(
        self,
        survey: dict | None = None,
        use_particle: bool = False,
        calibrate_first: bool = True,
    ) -> dict:
        from core.distance import calibrate_path_loss, path_loss_error_metrics

        if survey is None:
            survey = self.simulate_observations()

        p_true = self.cfg.true_params
        results = []

        for ap in self.aps:
            bssid_h = _hmac_hex(ap.bssid, self.cfg.salt)
            xs, ys, rssis, dists = [], [], [], []
            for obs in survey["observations"]:
                for net in obs["networks"]:
                    if net["bssid_hmac"] == bssid_h:
                        xs.append(obs["floor_x"])
                        ys.append(obs["floor_y"])
                        rssis.append(net["rssi"])
                        dists.append(math.hypot(obs["floor_x"] - ap.x, obs["floor_y"] - ap.y))

            if len(xs) < 3:
                results.append({
                    "ssid": ap.ssid,
                    "n_obs": len(xs),
                    "success": False,
                    "message": "Observasi kurang",
                })
                continue

            params = p_true
            cal_metrics_before = None
            cal_metrics_after = None
            if calibrate_first and len(dists) >= 2:
                default = PathLossParams(rssi_1m=-40.0, n=2.5, wall_db=0.0)
                cal_metrics_before = path_loss_error_metrics(dists, rssis, default)
                try:
                    params = calibrate_path_loss(dists, rssis)
                    cal_metrics_after = path_loss_error_metrics(dists, rssis, params)
                except ValueError:
                    params = p_true

            obs_xy = list(zip(xs, ys))
            if use_particle:
                est = estimate_position_particle(obs_xy, rssis, params, seed=self.cfg.seed)
            else:
                est = estimate_position_wls(obs_xy, rssis, params)

            error_m = None
            if est.success:
                error_m = math.hypot(est.x - ap.x, est.y - ap.y)

            results.append({
                "ssid": ap.ssid,
                "true_xy": [ap.x, ap.y],
                "estimated_xy": [est.x, est.y] if est.success else None,
                "error_m": round(error_m, 3) if error_m is not None else None,
                "success": est.success,
                "method": est.method,
                "residual_rms": round(est.residual_rms, 3) if est.success else None,
                "n_obs": est.n_observations,
                "message": est.message,
                "calibration_before": cal_metrics_before,
                "calibration_after": cal_metrics_after,
                "params_used": params.to_dict(),
            })

        errors = [r["error_m"] for r in results if r.get("error_m") is not None]
        summary = {
            "n_aps": len(self.aps),
            "n_successful": sum(1 for r in results if r["success"]),
            "median_error_m": float(np.median(errors)) if errors else None,
            "mean_error_m": float(np.mean(errors)) if errors else None,
            "max_error_m": float(np.max(errors)) if errors else None,
            "per_ap": results,
        }
        return summary

    def save_demo(self, path: str | Path) -> Path:
        path = Path(path)
        survey = self.simulate_observations()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(survey, indent=2), encoding="utf-8")
        return path
