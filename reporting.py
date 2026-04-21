"""Human-readable reporting. Converts scoring output into text."""

from __future__ import annotations

from scoring import determine_main_issue, mean


# -----------------------------
# WORD PICKERS
# -----------------------------
def describe_temperature(avg_temp: float) -> str:
    if avg_temp >= 16:
        return "warm"
    if avg_temp >= 12:
        return "mild"
    if avg_temp >= 9:
        return "cool"
    return "cold"


def describe_wind(avg_wind: float) -> str:
    if avg_wind <= 10:
        return "light winds"
    if avg_wind <= 16:
        return "a light breeze"
    if avg_wind <= 22:
        return "a noticeable breeze"
    if avg_wind <= 28:
        return "windy conditions"
    return "very windy conditions"


def describe_rain(total_precip: float, wet_hours: int, longest_rain_streak: int) -> str:
    if wet_hours == 0:
        return "dry conditions"
    if longest_rain_streak >= 4 or total_precip >= 6:
        return "persistent rain"
    if wet_hours >= 3:
        return "showers at times"
    return "mostly dry conditions with a few showers"


# -----------------------------
# DAY + TRIP SUMMARIES
# -----------------------------
def build_day_summary(day: dict) -> str:
    if day.get("classification") == "No data":
        return "No forecast data available for this day."

    temp_text = describe_temperature(day["avg_temp"])
    wind_text = describe_wind(day["avg_wind"])
    rain_text = describe_rain(
        day["total_precip"], day["wet_hours"], day["longest_rain_streak"]
    )

    summary = f"{temp_text.capitalize()}, with {wind_text} and {rain_text}."

    good_hours = day["good_hours"]
    best_window = day["best_window"]

    if good_hours >= 5 and best_window:
        summary += f" Plenty of usable outdoor time, especially {best_window}."
    elif good_hours >= 2 and best_window:
        summary += f" There should be some worthwhile time outside, mainly {best_window}."
    else:
        summary += " Very little worthwhile outdoor time is expected."

    return summary


def _issue_sentence(main_issue: str | None) -> str:
    if main_issue is None:
        return "No single weather factor stands out as a problem."
    if main_issue == "multiple":
        return "Multiple weather factors are working against the stay."
    if main_issue == "wind":
        return "The main thing spoiling the stay is the wind."
    if main_issue == "rain":
        return "The main thing spoiling the stay is the rain pattern."
    if main_issue == "temperature":
        return "The main weakness is cooler temperatures."
    return "The main issue is the lack of solid outdoor windows."


def build_trip_summary(result: dict) -> str:
    days = result["days"]
    best_day = max(days, key=lambda d: d["score"])
    poor_days = sum(1 for d in days if d["score"] < 45)
    good_days = sum(1 for d in days if d["score"] >= 60)

    main_issue = determine_main_issue(
        mean([d["temp_score"] for d in days]),
        mean([d["wind_score"] for d in days]),
        mean([d["rain_score"] for d in days]),
        mean([d["usable_score"] for d in days]),
    )

    intros = {
        "GO": "This looks worth the drive.",
        "PROBABLY GO": "This looks workable overall, though not perfect.",
        "BORDERLINE": "This is a close call.",
        "DON'T GO": "This does not look worth the drive.",
    }
    intro = intros.get(result["recommendation"], "")

    return (
        f"{intro} {_issue_sentence(main_issue)} "
        f"There are {good_days} good day(s) and {poor_days} poor day(s). "
        f"The best day looks to be {best_day['date'].strftime('%d-%m-%Y')}."
    )


# -----------------------------
# FULL REPORT (string + stdout versions)
# -----------------------------
def format_report(location_info: dict, result: dict) -> str:
    lines = []
    lines.append("=" * 60)
    lines.append("HOLIDAY DECISION REPORT")
    lines.append("=" * 60)
    lines.append(
        f"Location: {location_info['name']}, "
        f"{location_info.get('admin1', '')}, "
        f"{location_info.get('country', '')}"
    )
    lines.append(f"Arrival: {result['arrival_date'].strftime('%d-%m-%Y')}")
    lines.append(f"Nights: {result['nights']}")
    lines.append(f"Recommendation: {result['recommendation']}")
    lines.append(f"Stay score: {result['avg_score']}/100")
    lines.append("Why: " + "; ".join(result["reasons"]))
    lines.append("-" * 60)

    lines.append("OVERALL SUMMARY")
    lines.append(build_trip_summary(result))
    lines.append("-" * 60)

    lines.append("DAY-BY-DAY FORECAST SUMMARY")
    for day in result["days"]:
        lines.append(
            f"{day['date'].strftime('%d-%m-%Y')} | "
            f"{day['classification']:9} | "
            f"score {day['score']:>5} | "
            f"temp {day['avg_temp']:>4}°C | "
            f"wind {day['avg_wind']:>4} mph | "
            f"rain {day['total_precip']:>4} mm | "
            f"good hrs {day['good_hours']}"
        )
        lines.append(f"  {build_day_summary(day)}")
        if day["best_window"]:
            lines.append(f"  Best outdoor window: {day['best_window']}")
        lines.append("")

    lines.append("-" * 60)
    lines.append(
        "Tip: Tune the thresholds after a few real trips so it matches your family better."
    )
    return "\n".join(lines)


def print_report(location_info: dict, result: dict) -> None:
    print("\n" + format_report(location_info, result))
