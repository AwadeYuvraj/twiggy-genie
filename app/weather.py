"""Today's weather in a city, from Open-Meteo: free, no key. Only the city's centre is sent, never anything about the user."""
import logging
import re
import time
from typing import Literal

import httpx2
from pydantic import BaseModel

from app.profiles import CITY_CENTRES

log = logging.getLogger("weather")
KEEP_SECONDS = 1200
_cache: dict[str, tuple[float, "Weather"]] = {}

ASKED = re.compile(r"\bweather\b|\brain(s|y|ing)?\b|\bmausam\b|\bba+rish\b|\bgarmi\b|\bthand\b|\b(hot|cold) (day|outside)\b", re.I)
SUITS = {
    "rain": "Something hot and crisp, such as pav bhaji, vada pav or manchurian",
    "hot": "Something light or cool, such as a salad, bhel puri or fruit custard",
    "cold": "Something warm and rich, such as dal makhani, biryani or paratha",
    "mild": "Anything that suits the time of day",
}


class Weather(BaseModel):
    kind: Literal["rain", "hot", "cold", "mild"]
    degrees: int
    suits: str


def _read(code: int, degrees: float) -> Weather:
    """`code` is a WMO weather code: 51 to 67 and 80 to 99 are drizzle, rain and thunderstorms."""
    kind = "rain" if 51 <= code <= 67 or 80 <= code <= 99 else "hot" if degrees >= 30 else "cold" if degrees <= 19 else "mild"
    return Weather(kind=kind, degrees=round(degrees), suits=SUITS[kind])


async def today(city: str) -> Weather | None:
    """None when the service cannot be reached: the app then goes by the time of day only."""
    saved = _cache.get(city)
    if saved and time.monotonic() - saved[0] < KEEP_SECONDS:
        return saved[1]
    lat, lng = CITY_CENTRES[city]
    try:
        async with httpx2.AsyncClient(timeout=3) as web:
            reply = await web.get("https://api.open-meteo.com/v1/forecast",
                                  params={"latitude": lat, "longitude": lng, "current": "temperature_2m,weather_code"})
        now = reply.raise_for_status().json()["current"]
        found = _read(now["weather_code"], now["temperature_2m"])
    except (httpx2.HTTPError, KeyError, ValueError, TypeError) as error:
        log.warning("No weather: %s", type(error).__name__)
        return None
    _cache[city] = (time.monotonic(), found)
    return found
