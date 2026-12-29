"""Integration tests for the survey simulator."""

import pytest
from simulator.simulator import SurveySimulator, SimulationConfig, AccessPoint
from simulator.calibrate import run_calibration_report
from core.distance import PathLossParams


def test_default_scenario_generates_observations():
    sim = SurveySimulator()
    sim.default_scenario()
    survey = sim.simulate_observations()
    assert survey["schema_version"] == "1.0.0"
    assert len(survey["observations"]) > 5
    assert "networks" in survey["observations"][0]
    net = survey["observations"][0]["networks"][0]
    assert len(net["bssid_hmac"]) == 64
    assert "rssi" in net


def test_evaluate_positioning_returns_metrics():
    cfg = SimulationConfig(
        true_params=PathLossParams(-42.0, 2.8),
        noise_std=2.0,
        n_survey_points=35,
        seed=123,
    )
    sim = SurveySimulator(cfg)
    sim.default_scenario()
    report = sim.evaluate_positioning(calibrate_first=True)
    assert report["n_aps"] == 3
    assert report["n_successful"] >= 1
    if report["median_error_m"] is not None:
        assert report["median_error_m"] < 12.0


def test_calibration_report():
    report = run_calibration_report(seed=99, n_points=28)
    assert "wls" in report
    assert "particle_filter" in report
    assert report["config"]["seed"] == 99


def test_hmac_consistent():
    sim = SurveySimulator()
    sim.default_scenario()
    s1 = sim.simulate_observations()
    bssids = set()
    for obs in s1["observations"]:
        for n in obs["networks"]:
            bssids.add(n["bssid_hmac"])
    assert len(bssids) >= 2
