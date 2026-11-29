"""Open-Meteo location and weather lookups; pure weather-to-mood mapping."""
from dataclasses import dataclass
from math import isfinite
from urllib.parse import urlencode

from .transport import AppError, request_json

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
FIELDS = "temperature_2m,weather_code"

# WMO weather interpretation codes documented by Open-Meteo.
CONDITIONS = {
    0: ("Clear sky", "cheerful"),
    1: ("Mainly clear", "pleasant"),
    2: ("Partly cloudy", "thoughtful"),
    3: ("Overcast", "melancholic"),
    45: ("Fog", "mysterious"), 48: ("Rime fog", "mysterious"),
    51: ("Light drizzle", "romantic"), 53: ("Drizzle", "romantic"), 55: ("Heavy drizzle", "emotional"),
    56: ("Light freezing drizzle", "romantic"), 57: ("Freezing drizzle", "emotional"),
    61: ("Light rain", "romantic"), 63: ("Moderate rain", "emotional"), 65: ("Heavy rain", "dramatic"),
    66: ("Light freezing rain", "emotional"), 67: ("Heavy freezing rain", "dramatic"),
    71: ("Light snow", "serene"), 73: ("Snow", "serene"), 75: ("Heavy snow", "peaceful"),
    77: ("Snow grains", "peaceful"),
    80: ("Light rain showers", "romantic"), 81: ("Rain showers", "emotional"), 82: ("Violent rain showers", "dramatic"),
    85: ("Light snow showers", "serene"), 86: ("Heavy snow showers", "peaceful"),
    95: ("Thunderstorm", "intense"), 96: ("Thunderstorm with hail", "intense"), 99: ("Heavy thunderstorm with hail", "intense"),
}


@dataclass(frozen=True)
class Place:
    label: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Weather:
    description: str
    temperature: float
    local_time: str
    mood: str


def coordinates(latitude: float, longitude: float, label: str = "Selected location") -> Place:
    if not (isfinite(latitude) and isfinite(longitude) and -90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise AppError("Coordinates must be valid latitude (-90 to 90) and longitude (-180 to 180).")
    return Place(label, latitude, longitude)


def city_options(city: str, country: str | None = None) -> list[Place]:
    args = {"name": city, "count": 5, "language": "en", "format": "json"}
    if country:
        args["countryCode"] = country
    response = request_json(GEOCODE + "?" + urlencode(args))
    results = response.get("results", [])
    if not isinstance(results, list):
        raise AppError("City lookup returned an unexpected response.")
    places = []
    for row in results:
        try:
            parts = dict.fromkeys(str(row[key]) for key in ("name", "admin1", "country") if row.get(key))
            if not parts:
                continue
            place = coordinates(float(row["latitude"]), float(row["longitude"]), ", ".join(parts))
            if place not in places:
                places.append(place)
        except (AppError, AttributeError, KeyError, TypeError, ValueError):
            continue
    if not places:
        raise AppError("City not found. Check the spelling, try a country code, or enter coordinates.")
    return places


def mood_for(code: int, temperature: float) -> tuple[str, str]:
    description, mood = CONDITIONS.get(code, ("Unknown condition", "general"))
    if code in (0, 1, 2) or code not in CONDITIONS:
        if temperature > 30:
            mood = "summer"
        elif temperature < 10:
            mood = "cozy"
    return description, mood


def current_weather(place: Place) -> Weather:
    params = {
        "latitude": place.latitude, "longitude": place.longitude,
        "current": FIELDS, "timezone": "auto", "temperature_unit": "celsius",
    }
    response = request_json(FORECAST + "?" + urlencode(params))
    try:
        current = response["current"]
        temp = current["temperature_2m"]
        code = current["weather_code"]
        stamp = current["time"]
        if type(temp) not in (int, float) or not isfinite(temp) or type(code) is not int or not isinstance(stamp, str) or not stamp:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise AppError("Open-Meteo returned incomplete current weather; no playlist was created.") from None
    description, mood = mood_for(code, temp)
    return Weather(description, temp, stamp, mood)
