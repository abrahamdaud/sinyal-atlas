"""Jalankan laporan kalibrasi + evaluasi posisi untuk README / CI."""

from __future__ import annotations

import json
from pathlib import Path

from .simulator import SurveySimulator, SimulationConfig
from core.distance import PathLossParams


def run_calibration_report(seed: int = 42, n_points: int = 30) -> dict:
    cfg = SimulationConfig(
        true_params=PathLossParams(rssi_1m=-42.0, n=2.8, wall_db=0.0),
        noise_std=3.5,
        n_survey_points=n_points,
        area_size_m=30.0,
        seed=seed,
    )
    sim = SurveySimulator(cfg)
    sim.default_scenario()
    survey = sim.simulate_observations()

    report_wls = sim.evaluate_positioning(survey, use_particle=False, calibrate_first=True)
    report_pf = sim.evaluate_positioning(survey, use_particle=True, calibrate_first=True)

    return {
        "config": {
            "true_rssi_1m": cfg.true_params.rssi_1m,
            "true_n": cfg.true_params.n,
            "noise_std": cfg.noise_std,
            "n_survey_points": n_points,
            "area_m": cfg.area_size_m,
            "seed": seed,
        },
        "wls": report_wls,
        "particle_filter": report_pf,
    }


def main() -> None:
    report = run_calibration_report()
    out = Path(__file__).resolve().parent.parent / "data" / "demo" / "calibration_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("=== Laporan Kalibrasi Simulator ===")
    print(f"Seed: {report['config']['seed']}")
    print(f"WLS median error: {report['wls']['median_error_m']} m")
    print(f"Particle median error: {report['particle_filter']['median_error_m']} m")
    print(f"Laporan disimpan: {out}")


if __name__ == "__main__":
    main()
