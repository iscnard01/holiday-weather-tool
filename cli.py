"""Command-line entry point for the trip decider."""

from datetime import datetime

from config import (
    FIXED_LATITUDE,
    FIXED_LONGITUDE,
    FIXED_TIMEZONE,
    LOCATION_QUERY,
    USE_FIXED_LOCATION,
)
from reporting import print_report
from scoring import decide_trip
from weather import WeatherServiceError, fetch_and_parse, geocode_location


def resolve_location() -> dict:
    if USE_FIXED_LOCATION:
        return {
            "name": "Rosbeg",
            "admin1": "Donegal",
            "country": "Ireland",
            "latitude": FIXED_LATITUDE,
            "longitude": FIXED_LONGITUDE,
            "timezone": FIXED_TIMEZONE,
        }
    return geocode_location(LOCATION_QUERY)


def main() -> None:
    try:
        location_info = resolve_location()
    except (WeatherServiceError, ValueError) as e:
        print(f"Could not resolve location: {e}")
        return

    print("Resolved location:")
    print(location_info)

    arrival_str = input("\nEnter arrival date (DD-MM-YYYY): ").strip()
    nights_str = input("Enter number of nights: ").strip()

    try:
        arrival_date = datetime.strptime(arrival_str, "%d-%m-%Y").date()
        nights = int(nights_str)
    except ValueError as e:
        print(f"Invalid input: {e}")
        return

    try:
        hourly_rows = fetch_and_parse(
            location_info["latitude"],
            location_info["longitude"],
            timezone=location_info["timezone"],
        )
    except WeatherServiceError as e:
        print(f"\nWeather service problem: {e}")
        return

    available_dates = sorted({r["date"] for r in hourly_rows})
    if available_dates:
        print(
            f"\nForecast available from "
            f"{available_dates[0].strftime('%d-%m-%Y')} to "
            f"{available_dates[-1].strftime('%d-%m-%Y')}"
        )

    try:
        result = decide_trip(hourly_rows, arrival_date, nights)
    except ValueError as e:
        print(f"\nInput error: {e}")
        return

    print_report(location_info, result)


if __name__ == "__main__":
    main()
