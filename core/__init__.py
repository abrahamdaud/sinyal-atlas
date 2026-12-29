"""SinyalAtlas core library: path-loss, filters, positioning, security."""

from .distance import (
    distance_from_rssi,
    rssi_from_distance,
    calibrate_path_loss,
    apply_wall_attenuation,
)
from .filters import median_filter, kalman_1d, filter_rssi_series
from .positioning import (
    estimate_position_wls,
    estimate_position_particle,
    UncertaintyEllipse,
    PositionEstimate,
)
from .security import classify_security, score_evil_twin, SecurityLabel

__all__ = [
    "distance_from_rssi",
    "rssi_from_distance",
    "calibrate_path_loss",
    "apply_wall_attenuation",
    "median_filter",
    "kalman_1d",
    "filter_rssi_series",
    "estimate_position_wls",
    "estimate_position_particle",
    "UncertaintyEllipse",
    "PositionEstimate",
    "classify_security",
    "score_evil_twin",
    "SecurityLabel",
]

__version__ = "0.1.0"
