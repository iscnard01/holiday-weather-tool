"""Tunable thresholds and defaults for the trip decider."""

# -----------------------------
# DEFAULT LOCATION
# -----------------------------
LOCATION_QUERY = "Rosbeg, Donegal, Ireland"

USE_FIXED_LOCATION = True
FIXED_LATITUDE = 54.8207
FIXED_LONGITUDE = -8.5320
FIXED_TIMEZONE = "Europe/Dublin"

# -----------------------------
# FAMILY OUTDOOR HOURS
# -----------------------------
FAMILY_HOUR_START = 8   # 08:00
FAMILY_HOUR_END = 20    # up to but not including 20:00

# -----------------------------
# SCORING THRESHOLDS
# -----------------------------
CONFIG = {
    # Temperature thresholds (°C)
    "temp_poor": 8,
    "temp_ok": 11,
    "temp_usable": 13,   # used for usable-hour and best-window checks
    "temp_good": 15,
    "temp_great": 18,

    # Wind thresholds (mph)
    "wind_great": 8,
    "wind_good": 13,
    "wind_ok": 18,
    "wind_poor": 25,

    # Rain thresholds (mm/hour)
    "rain_dry": 0.10,
    "rain_light": 0.6,
    "rain_wet": 1.2,
}

# -----------------------------
# STAY-LEVEL SCORING WEIGHTS
# -----------------------------
SCORE_WEIGHTS = {
    "temperature": 0.20,
    "wind": 0.34,
    "rain": 0.28,
    "usable": 0.18,
}

# -----------------------------
# MAIN-ISSUE DETECTION
# -----------------------------
# If the lowest score is above this, there is no dominant weakness.
MAIN_ISSUE_SCORE_CEILING = 65
# If the gap between the lowest and second-lowest score is below this,
# weaknesses are considered balanced rather than dominated by one factor.
MAIN_ISSUE_GAP_THRESHOLD = 8
