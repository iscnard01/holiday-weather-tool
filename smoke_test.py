"""Quick smoke test with fake forecast data — no network required.
Run with: python smoke_test.py
"""

from datetime import date, datetime, timedelta

from reporting import format_report
from scoring import decide_trip


def make_fake_rows(start: date, days: int = 10) -> list[dict]:
    """Generate plausible 24h-per-day fake rows for testing."""
    rows = []
    for d in range(days):
        day = start + timedelta(days=d)
        for hour in range(24):
            # Mild day: 13°C, 12mph wind, 0.1mm rain
            rows.append({
                "datetime": datetime.combine(day, datetime.min.time()).replace(hour=hour),
                "date": day,
                "hour": hour,
                "temperature": 13.0 + (d % 3),  # 13-15
                "precipitation": 0.1 if hour in (14, 15) else 0.0,
                "precip_prob": 20,
                "rain": 0.1 if hour in (14, 15) else 0.0,
                "showers": 0.0,
                "wind": 12.0 + (d % 2) * 3,
                "gust": 16.0 + (d % 2) * 3,
                "weather_code": 1,
            })
    return rows


def main():
    start = date.today()
    rows = make_fake_rows(start, days=10)

    location_info = {
        "name": "Rosbeg",
        "admin1": "Donegal",
        "country": "Ireland",
        "latitude": 54.8207,
        "longitude": -8.5320,
        "timezone": "Europe/Dublin",
    }

    result = decide_trip(rows, arrival_date=start + timedelta(days=2), nights=3)
    print(format_report(location_info, result))


if __name__ == "__main__":
    main()
