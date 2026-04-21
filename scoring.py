"""Pure scoring logic. No network or file I/O — safe to call from anywhere."""

from __future__ import annotations

from datetime import date, timedelta

from config import (
    CONFIG,
    FAMILY_HOUR_END,
    FAMILY_HOUR_START,
    MAIN_ISSUE_GAP_THRESHOLD,
    MAIN_ISSUE_SCORE_CEILING,
    SCORE_WEIGHTS,
)


# -----------------------------
# HELPERS
# -----------------------------
def clamp(value: float, low: float = 0, high: float = 100) -> float:
    return max(low, min(high, value))


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0


def weighted_mean(items: list[tuple[float, float]]) -> float:
    total_weight = sum(w for _, w in items)
    if total_weight == 0:
        return 0
    return sum(value * weight for value, weight in items) / total_weight


# -----------------------------
# SHARED RAIN STATS
# -----------------------------
def rain_stats(day_hours: list[dict]) -> dict:
    """Compute all rain-related aggregates in one pass. Used by both the
    rain score and the day-level summary so definitions can't drift.
    """
    c = CONFIG
    dry_hours = 0
    light_hours = 0
    wet_hours_over_light = 0
    wet_hours = 0  # any hour above the dry threshold
    total_precip = 0.0
    longest_streak = 0
    current_streak = 0

    for row in day_hours:
        p = row["precipitation"]
        total_precip += p

        if p <= c["rain_dry"]:
            dry_hours += 1
            current_streak = 0
        else:
            wet_hours += 1
            current_streak += 1
            longest_streak = max(longest_streak, current_streak)

            if p <= c["rain_light"]:
                light_hours += 1
            else:
                wet_hours_over_light += 1

    return {
        "dry_hours": dry_hours,
        "light_hours": light_hours,
        "wet_hours_over_light": wet_hours_over_light,
        "wet_hours": wet_hours,
        "total_precip": round(total_precip, 2),
        "longest_streak": longest_streak,
    }


# -----------------------------
# INDIVIDUAL SCORES
# -----------------------------
def temperature_score(avg_temp: float) -> float:
    c = CONFIG

    if avg_temp >= c["temp_great"]:
        return 100

    if avg_temp >= c["temp_good"]:
        span = c["temp_great"] - c["temp_good"]
        return 70 + 30 * ((avg_temp - c["temp_good"]) / span if span else 1)

    if avg_temp >= c["temp_ok"]:
        span = c["temp_good"] - c["temp_ok"]
        return 35 + 35 * ((avg_temp - c["temp_ok"]) / span if span else 1)

    if avg_temp >= c["temp_poor"]:
        span = c["temp_ok"] - c["temp_poor"]
        return 10 + 25 * ((avg_temp - c["temp_poor"]) / span if span else 1)

    return 0


def wind_score(avg_wind: float, avg_gust: float) -> float:
    c = CONFIG

    if avg_wind <= c["wind_great"]:
        base = 100
    elif avg_wind <= c["wind_good"]:
        span = c["wind_good"] - c["wind_great"]
        base = 80 + 20 * (1 - ((avg_wind - c["wind_great"]) / span if span else 1))
    elif avg_wind <= c["wind_ok"]:
        span = c["wind_ok"] - c["wind_good"]
        base = 50 + 30 * (1 - ((avg_wind - c["wind_good"]) / span if span else 1))
    elif avg_wind <= c["wind_poor"]:
        span = c["wind_poor"] - c["wind_ok"]
        base = 20 + 30 * (1 - ((avg_wind - c["wind_ok"]) / span if span else 1))
    else:
        base = 0

    # Penalise gusty days
    gust_penalty = max(0, avg_gust - avg_wind) * 1.2
    return clamp(base - gust_penalty)


def rain_score(stats: dict) -> float:
    """Score a day's rain from the shared rain_stats output."""
    score = 100
    score -= stats["light_hours"] * 6
    score -= stats["wet_hours_over_light"] * 12
    score -= max(0, stats["longest_streak"] - 1) * 8
    score -= max(0, stats["total_precip"] - 2.0) * 3
    score += stats["dry_hours"] * 1.5
    return clamp(score)


def usable_hour_score(day_hours: list[dict]) -> tuple[float, int]:
    c = CONFIG
    good_hours = 0

    for row in day_hours:
        temp_ok = row["temperature"] >= c["temp_usable"]
        wind_ok = row["wind"] <= c["wind_ok"]
        rain_ok = row["precipitation"] <= c["rain_light"]

        if temp_ok and wind_ok and rain_ok:
            good_hours += 1

    total_hours = len(day_hours) if day_hours else 1
    return clamp((good_hours / total_hours) * 100), good_hours


# -----------------------------
# CLASSIFICATION + BEST WINDOW
# -----------------------------
def classify_day(score: float) -> str:
    if score >= 75:
        return "Excellent"
    if score >= 60:
        return "Good"
    if score >= 45:
        return "Mixed"
    return "Poor"


def find_best_outdoor_window(day_hours: list[dict]) -> str | None:
    c = CONFIG
    best_start = None
    best_end = None
    current_start = None

    for row in day_hours:
        usable = (
            row["temperature"] >= c["temp_usable"]
            and row["wind"] <= c["wind_ok"]
            and row["precipitation"] <= c["rain_light"]
        )

        if usable:
            if current_start is None:
                current_start = row["hour"]
            current_end = row["hour"] + 1
            if best_start is None or (current_end - current_start) > (best_end - best_start):
                best_start = current_start
                best_end = current_end
        else:
            current_start = None

    if best_start is None:
        return None

    return f"{best_start:02d}:00–{best_end:02d}:00"


# -----------------------------
# MAIN-ISSUE DETECTION
# -----------------------------
def determine_main_issue(
    temp_score: float, wind_score_val: float, rain_score_val: float, usable_score: float
) -> str | None:
    """Identify the dominant weather weakness.

    Returns:
        None           — everything is acceptable (lowest score above ceiling)
        'multiple'     — several factors are poor and none clearly dominates
        dimension name — one factor is clearly worse than the others
    """
    scores = {
        "temperature": temp_score,
        "wind": wind_score_val,
        "rain": rain_score_val,
        "usable time": usable_score,
    }

    sorted_scores = sorted(scores.values())
    lowest = sorted_scores[0]
    second_lowest = sorted_scores[1]

    if lowest >= MAIN_ISSUE_SCORE_CEILING:
        return None
    if (second_lowest - lowest) < MAIN_ISSUE_GAP_THRESHOLD:
        return "multiple"

    return min(scores, key=scores.get)


# -----------------------------
# DAY SCORING
# -----------------------------
def _empty_day_result(target_date: date) -> dict:
    return {
        "date": target_date,
        "score": 0,
        "classification": "No data",
        "avg_temp": 0,
        "avg_wind": 0,
        "avg_gust": 0,
        "good_hours": 0,
        "temp_score": 0,
        "wind_score": 0,
        "rain_score": 0,
        "usable_score": 0,
        "total_precip": 0,
        "wet_hours": 0,
        "longest_rain_streak": 0,
        "best_window": None,
        "summary": None,  # filled in by reporting layer
        "main_issue": "no data",
    }


def aggregate_day_stats(day_hours: list[dict]) -> dict:
    """Compute raw aggregates from a day's hourly rows."""
    rain = rain_stats(day_hours)
    return {
        "avg_temp": mean([r["temperature"] for r in day_hours]),
        "avg_wind": mean([r["wind"] for r in day_hours]),
        "avg_gust": mean([r["gust"] for r in day_hours]),
        "rain": rain,
    }


def score_day(all_rows: list[dict], target_date: date) -> dict:
    day_hours = [
        r for r in all_rows
        if r["date"] == target_date and FAMILY_HOUR_START <= r["hour"] < FAMILY_HOUR_END
    ]

    if not day_hours:
        return _empty_day_result(target_date)

    stats = aggregate_day_stats(day_hours)
    rain = stats["rain"]

    t_score = temperature_score(stats["avg_temp"])
    w_score = wind_score(stats["avg_wind"], stats["avg_gust"])
    r_score = rain_score(rain)
    u_score, good_hours = usable_hour_score(day_hours)

    final_score = (
        SCORE_WEIGHTS["temperature"] * t_score
        + SCORE_WEIGHTS["wind"] * w_score
        + SCORE_WEIGHTS["rain"] * r_score
        + SCORE_WEIGHTS["usable"] * u_score
    )

    return {
        "date": target_date,
        "score": round(final_score, 1),
        "classification": classify_day(final_score),
        "avg_temp": round(stats["avg_temp"], 1),
        "avg_wind": round(stats["avg_wind"], 1),
        "avg_gust": round(stats["avg_gust"], 1),
        "good_hours": good_hours,
        "temp_score": round(t_score, 1),
        "wind_score": round(w_score, 1),
        "rain_score": round(r_score, 1),
        "usable_score": round(u_score, 1),
        "total_precip": round(rain["total_precip"], 1),
        "wet_hours": rain["wet_hours"],
        "longest_rain_streak": rain["longest_streak"],
        "best_window": find_best_outdoor_window(day_hours),
        "main_issue": determine_main_issue(t_score, w_score, r_score, u_score),
        # summary filled in by the reporting layer
    }


# -----------------------------
# STAY-LEVEL DECISION
# -----------------------------
def _recommend(nights: int, avg_score: float, excellent_days: int, good_days: int, poor_days: int) -> str:
    if nights <= 2:
        if avg_score >= 68 and excellent_days >= 1 and poor_days == 0:
            return "GO"
        if avg_score >= 58 and good_days >= 2 and poor_days <= 1:
            return "PROBABLY GO"
        if avg_score >= 48:
            return "BORDERLINE"
        return "DON'T GO"

    if nights == 3:
        if avg_score >= 62 and good_days >= 2 and poor_days <= 1:
            return "GO"
        if avg_score >= 54 and good_days >= 2:
            return "PROBABLY GO"
        if avg_score >= 46:
            return "BORDERLINE"
        return "DON'T GO"

    # 4+ nights
    if avg_score >= 56 and good_days >= 2:
        return "GO"
    if avg_score >= 48 and poor_days <= 2:
        return "PROBABLY GO"
    if avg_score >= 40:
        return "BORDERLINE"
    return "DON'T GO"


def score_stay(all_rows: list[dict], arrival_date: date, nights: int) -> dict:
    stay_dates = [arrival_date + timedelta(days=i) for i in range(nights + 1)]
    day_results = [score_day(all_rows, d) for d in stay_dates]

    # Arrival and departure days are partial-use
    weighted_scores = []
    for i, day in enumerate(day_results):
        weight = 0.7 if (i == 0 or i == len(day_results) - 1) else 1.0
        weighted_scores.append((day["score"], weight))

    avg_score = round(weighted_mean(weighted_scores), 1)
    excellent_days = sum(1 for d in day_results if d["score"] >= 75)
    good_days = sum(1 for d in day_results if d["score"] >= 60)
    poor_days = sum(1 for d in day_results if d["score"] < 45)
    total_good_hours = sum(d["good_hours"] for d in day_results)

    recommendation = _recommend(nights, avg_score, excellent_days, good_days, poor_days)

    reasons = []
    if poor_days:
        reasons.append(f"{poor_days} poor day(s)")
    if excellent_days:
        reasons.append(f"{excellent_days} excellent day(s)")
    reasons.append(f"{total_good_hours} good outdoor hour(s) across the stay")

    return {
        "arrival_date": arrival_date,
        "nights": nights,
        "avg_score": avg_score,
        "recommendation": recommendation,
        "reasons": reasons,
        "days": day_results,
    }


# -----------------------------
# VALIDATION
# -----------------------------
def validate_arrival_date(
    hourly_rows: list[dict], arrival_date: date, nights: int
) -> None:
    available_dates = sorted({r["date"] for r in hourly_rows})
    if not available_dates:
        raise ValueError("No forecast data was returned from the weather service.")

    first_date = available_dates[0]
    last_date = available_dates[-1]
    stay_end_date = arrival_date + timedelta(days=nights)

    if arrival_date < first_date or arrival_date > last_date:
        raise ValueError(
            f"Chosen arrival date {arrival_date.strftime('%d-%m-%Y')} is outside the available forecast range "
            f"({first_date.strftime('%d-%m-%Y')} to {last_date.strftime('%d-%m-%Y')})."
        )

    if stay_end_date > last_date:
        raise ValueError(
            f"The stay runs to {stay_end_date.strftime('%d-%m-%Y')}, but forecast data only goes up to "
            f"{last_date.strftime('%d-%m-%Y')}."
        )


# -----------------------------
# HIGH-LEVEL ENTRY POINT
# -----------------------------
def decide_trip(
    hourly_rows: list[dict], arrival_date: date, nights: int
) -> dict:
    """Validate and score a stay. Pure function — feed it pre-fetched rows."""
    validate_arrival_date(hourly_rows, arrival_date, nights)
    return score_stay(hourly_rows, arrival_date, nights)
