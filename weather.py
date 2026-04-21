"""Weather data fetching and parsing. All network I/O lives here."""

from __future__ import annotations

import json
import socket
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


class WeatherServiceError(Exception):
    """Raised when the weather service can't be reached or returns bad data."""


# -----------------------------
# NETWORK
# -----------------------------
def get_json(url: str, timeout: float = 30) -> dict:
    try:
        with urlopen(url, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as e:
        raise WeatherServiceError(
            f"Weather service returned HTTP {e.code}: {e.reason}"
        ) from e
    except URLError as e:
        raise WeatherServiceError(
            f"Could not reach weather service: {e.reason}"
        ) from e
    except socket.timeout as e:
        raise WeatherServiceError("Weather service timed out") from e
    except json.JSONDecodeError as e:
        raise WeatherServiceError("Weather service returned invalid JSON") from e


def _coerce(value, default=0):
    """Open-Meteo returns None at the far edge of the forecast window.
    Replace None with a safe default so arithmetic downstream doesn't crash.
    """
    return default if value is None else value


# -----------------------------
# LOCATION
# -----------------------------
def geocode_location(query: str) -> dict:
    params = {
        "name": query,
        "count": 5,
        "language": "en",
        "format": "json",
    }
    url = f"https://geocoding-api.open-meteo.com/v1/search?{urlencode(params)}"
    data = get_json(url)

    results = data.get("results", [])
    if not results:
        raise ValueError(f"No location found for: {query}")

    best = results[0]
    return {
        "name": best.get("name", query),
        "admin1": best.get("admin1", ""),
        "country": best.get("country", ""),
        "latitude": best["latitude"],
        "longitude": best["longitude"],
        "timezone": best.get("timezone", "auto"),
    }


# -----------------------------
# FORECAST
# -----------------------------
def fetch_hourly_forecast(
    latitude: float, longitude: float, timezone: str = "auto"
) -> dict:
    hourly_vars = [
        "temperature_2m",
        "precipitation",
        "precipitation_probability",
        "rain",
        "showers",
        "wind_speed_10m",
        "wind_gusts_10m",
        "weather_code",
    ]

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(hourly_vars),
        "forecast_days": 16,
        "timezone": timezone,
        "temperature_unit": "celsius",
        "wind_speed_unit": "mph",
        "precipitation_unit": "mm",
    }

    url = f"https://api.open-meteo.com/v1/forecast?{urlencode(params)}"
    return get_json(url)


def build_hourly_rows(forecast_json: dict) -> list[dict]:
    """Flatten Open-Meteo's columnar response into a list of per-hour dicts.
    Coerces any None values (common near the 16-day boundary) to zero.
    """
    hourly = forecast_json["hourly"]
    times = hourly["time"]

    rows = []
    for i, ts in enumerate(times):
        dt = datetime.fromisoformat(ts)
        rows.append({
            "datetime": dt,
            "date": dt.date(),
            "hour": dt.hour,
            "temperature": _coerce(hourly["temperature_2m"][i]),
            "precipitation": _coerce(hourly["precipitation"][i]),
            "precip_prob": _coerce(hourly["precipitation_probability"][i]),
            "rain": _coerce(hourly["rain"][i]),
            "showers": _coerce(hourly["showers"][i]),
            "wind": _coerce(hourly["wind_speed_10m"][i]),
            "gust": _coerce(hourly["wind_gusts_10m"][i]),
            "weather_code": _coerce(hourly["weather_code"][i]),
        })
    return rows


def fetch_and_parse(
    latitude: float, longitude: float, timezone: str = "auto"
) -> list[dict]:
    """Convenience: fetch the forecast and return the parsed hourly rows."""
    forecast_json = fetch_hourly_forecast(latitude, longitude, timezone)
    return build_hourly_rows(forecast_json)
