"""Weather monitoring service using live Open-Meteo API with simulated fallback."""

from datetime import datetime, timezone
from typing import Any, Dict, List
import httpx

from app.config import settings


WMO_CODE_DESCRIPTIONS = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def _build_advisory_note(rainfall_mm: float, wind_kmh: float, is_simulated: bool) -> List[str]:
    alerts: List[str] = []
    prefix = "[SIMULATED WEATHER ADVISORY]" if is_simulated else "[LIVE METEO OBSERVATION]"
    if rainfall_mm >= 35.0:
        alerts.append(f"{prefix} Heavy rainfall ({rainfall_mm:.1f} mm/h) — high flash-flood risk on low corridors.")
    elif rainfall_mm >= 10.0:
        alerts.append(f"{prefix} Moderate rainfall ({rainfall_mm:.1f} mm/h) — expect slower convoy speeds.")
    if wind_kmh >= 55.0:
        alerts.append(f"{prefix} Strong winds ({wind_kmh:.1f} km/h) — high-profile trucks advised caution.")
    if not alerts:
        alerts.append(f"{prefix} Weather conditions nominal for logistics operations.")
    return alerts


def get_weather_for_coordinates(
    latitude: float,
    longitude: float,
    disaster_type: str = "Flood",
) -> Dict[str, Any]:
    """Fetch live weather from Open-Meteo when reachable; otherwise return clearly labelled simulated weather."""
    if settings.WEATHER_API_PROVIDER == "open-meteo":
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "current": "temperature_2m,precipitation,rain,wind_speed_10m,weather_code",
            "timezone": "auto",
        }
        try:
            with httpx.Client(timeout=4.0) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
            current = data.get("current", {})
            temp = float(current.get("temperature_2m", 28.0))
            rainfall = float(current.get("rain", current.get("precipitation", 0.0)))
            wind_speed = float(current.get("wind_speed_10m", 12.0))
            code = int(current.get("weather_code", 0))
            condition = WMO_CODE_DESCRIPTIONS.get(code, f"Weather code {code}")
            return {
                "source": "live_open_meteo",
                "is_simulated": False,
                "label": "Live Weather API (Open-Meteo)",
                "temperature_c": round(temp, 1),
                "rainfall_mm": round(rainfall, 1),
                "wind_speed_kmh": round(wind_speed, 1),
                "condition": condition,
                "alerts": _build_advisory_note(rainfall, wind_speed, is_simulated=False),
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception:
            pass

    # Deterministic clearly-labelled simulated fallback based on disaster scenario
    sim_profiles = {
        "Flood": (26.4, 48.5, 34.0, "Simulated Heavy Monsoon Downpour"),
        "Cyclone": (25.1, 62.0, 88.0, "Simulated Cyclonic Storm Band"),
        "Heavy Rainfall": (24.8, 41.2, 29.5, "Simulated Persistent Heavy Rain"),
        "Landslide": (21.5, 29.0, 22.0, "Simulated Mountain Rain & Fog"),
        "Earthquake": (29.2, 0.0, 14.0, "Simulated Clear Post-Quake Conditions"),
    }
    temp, rain, wind, cond = sim_profiles.get(
        disaster_type, (27.5, 18.0, 24.0, "Simulated Moderate Weather")
    )
    return {
        "source": "simulated_weather_fallback",
        "is_simulated": True,
        "label": "SIMULATED WEATHER DATA (Not a real-world official warning)",
        "temperature_c": temp,
        "rainfall_mm": rain,
        "wind_speed_kmh": wind,
        "condition": cond,
        "alerts": _build_advisory_note(rain, wind, is_simulated=True),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
