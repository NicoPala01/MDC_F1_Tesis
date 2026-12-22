"""Thresholds for the 2025 teammate contrast.

Written before the season run. The results document cites the commit that
introduced this module. Do not retune these values after seeing effects.
"""

from __future__ import annotations

RACES_2025 = (
    "Australian Grand Prix",
    "Chinese Grand Prix",
    "Japanese Grand Prix",
    "Bahrain Grand Prix",
    "Saudi Arabian Grand Prix",
    "Miami Grand Prix",
    "Emilia Romagna Grand Prix",
    "Monaco Grand Prix",
    "Spanish Grand Prix",
    "Canadian Grand Prix",
    "Austrian Grand Prix",
    "British Grand Prix",
    "Belgian Grand Prix",
    "Hungarian Grand Prix",
    "Dutch Grand Prix",
    "Italian Grand Prix",
    "Azerbaijan Grand Prix",
    "Singapore Grand Prix",
    "United States Grand Prix",
    "Mexico City Grand Prix",
    "São Paulo Grand Prix",
    "Las Vegas Grand Prix",
    "Qatar Grand Prix",
    "Abu Dhabi Grand Prix",
)

# Shape features can be called style without the pace-matched sensitivity.
# The other primary features need that sensitivity to keep the style label.
SHAPE_FEATURES = ("trail_brake_frac", "coast_frac")
PRIMARY_FEATURES = (
    "trail_brake_frac",
    "coast_frac",
    "brake_point_rel",
    "throttle_attack",
)
EXPLORATORY_FEATURES = ("apex_speed_rel", "full_throttle_frac")
# Same exclusion the season matrix already uses. Fast throttle attack is the
# near-constant column LAP_MATRIX_DROP_COLUMNS drops.
CONFIRMATORY_CELLS = (
    ("trail_brake_frac", "slow"),
    ("trail_brake_frac", "medium"),
    ("trail_brake_frac", "fast"),
    ("coast_frac", "slow"),
    ("coast_frac", "medium"),
    ("coast_frac", "fast"),
    ("brake_point_rel", "slow"),
    ("brake_point_rel", "medium"),
    ("throttle_attack", "slow"),
    ("throttle_attack", "medium"),
)

# Physical units of the primary features. brake_point_rel is metres from
# onset to apex; the typology median cancels in the paired difference.
FEATURE_UNITS = {
    "trail_brake_frac": "fraction",
    "coast_frac": "fraction",
    "brake_point_rel": "m",
    "throttle_attack": "percent_per_s",
    "apex_speed_rel": "km/h",
    "full_throttle_frac": "fraction",
}

# Minimum relevant effects. 15 m is the centre of the 14–16 m brake-release
# noise already discussed for this project. The fraction floors are one
# twentieth of the window. 10 %/s is the floor for the smoothed p95 throttle rate.
MER = {
    "trail_brake_frac": 0.05,
    "coast_frac": 0.05,
    "brake_point_rel": 15.0,
    "throttle_attack": 10.0,
    "apex_speed_rel": 2.0,
    "full_throttle_frac": 0.05,
}

LAP_WINDOW = 2
TYRE_LIFE_TOL = 3
TYRE_LIFE_TOL_SENSITIVITY = (3, 5, 8)
PACE_LAP_TIME_TOL_S = 0.5
TRAFFIC_GAP_S = 1.5
TRAFFIC_GAP_SENSITIVITY_S = (1.0, 2.0)
TEAMMATE_GAP_S = 1.0
SURVIVAL_FRACTION_MAX_DIFF = 0.20
MIN_USEFUL_FRACTION = 0.50
MIN_MATCHED_LAPS = 10
MIN_VALID_RACES = 8
SIGN_CONSISTENCY_MIN = 0.70
BLOCK_LENGTH = 3
N_BOOT = 2000
SEED = 42
ALPHA = 0.05
Q_THRESHOLD = 0.05
EXACT_SIGNFLIP_MAX = 16
N_MONTE_CARLO = 5000
SATURATION_FRACTION = 0.95
TRIM_FRACTION = 0.01
SPEED_TRAP_MAX_KMH = 3.0
MIN_ZONE_SAMPLES = 2
NEGATIVE_CONTROL_MAX_RATE = 0.10
N_POWER_SIM = 200
POWER_TARGET = 0.80
ROBUST_Z_REPORT = 10.0
WINDOW_FALLBACK_LAPS = 5

# Fixed formula. d_tyre_life and lap are centered. Compound uses sum-to-zero
# coding so the intercept is the adjusted mean difference. Random intercepts
# are not in this string: groups = race, variance component = race:stint.
MIXED_FORMULA = "delta ~ d_tyre_life + C(compound, Sum) + lap"
MIXED_OPTIMIZERS = ("lbfgs", "powell")

PRIMARY_SESSION = "R"
FDR_FAMILY = "por_dupla"
# Ten confirmatory cells per pair. BH is the decision. BY is the sensitivity.
# A global BH across pairs is reported and is not the decision.


def confirmatory_family_size() -> int:
    return len(CONFIRMATORY_CELLS)
