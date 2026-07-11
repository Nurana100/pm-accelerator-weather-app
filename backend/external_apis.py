"""
All third-party API calls live here, isolated from Flask routes so they're
easy to test/swap.

APIs used:
- Nominatim (OpenStreetMap)  -> geocoding / location VALIDATION. Free, no key.
- OpenWeatherMap             -> current weather + 5 day / 3 hour forecast. Free key required.
- YouTube Data API v3        -> videos about the location. Free key, optional.
- REST Countries             -> bonus "creative" API: extra info about the country. Free, no key.
- Leaflet + OpenStreetMap tiles are used on the frontend for the map (no key needed).
"""
import os
import json
import requests

OPENWEATHER_API_KEY = os.environ.get("OPENWEATHER_API_KEY", "")
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY", "")

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OWM_CURRENT_URL = "https://api.openweathermap.org/data/2.5/weather"
OWM_FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"
YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
RESTCOUNTRIES_URL = "https://restcountries.com/v3.1/alpha/{code}"

HEADERS = {"User-Agent": "pma-weather-app-assessment/1.0"}


class LocationNotFoundError(Exception):
    pass


class WeatherAPIError(Exception):
    pass


def geocode_location(query: str):
    """
    Validates + resolves a free-text location string into coordinates.
    This is what stops garbage/incoherent locations from ever reaching
    the database - if Nominatim can't find it, we reject it.
    Returns dict: name, country, country_code, lat, lon
    """
    if not query or not query.strip():
        raise LocationNotFoundError("Location cannot be empty.")

    params = {"q": query.strip(), "format": "json", "limit": 1, "addressdetails": 1}
    resp = requests.get(NOMINATIM_URL, params=params, headers=HEADERS, timeout=10)
    resp.raise_for_status()
    results = resp.json()

    if not results:
        raise LocationNotFoundError(
            f"Could not find a real-world location matching '{query}'. "
            "Please check the spelling or try a nearby city/landmark."
        )

    top = results[0]
    address = top.get("address", {})
    return {
        "resolved_name": top.get("display_name", query),
        "country": address.get("country", ""),
        "country_code": (address.get("country_code") or "").upper(),
        "latitude": float(top["lat"]),
        "longitude": float(top["lon"]),
    }


def get_weather(lat: float, lon: float):
    """
    Fetches current conditions + a condensed 5-day forecast (one
    reading per day) from OpenWeatherMap.
    """
    if not OPENWEATHER_API_KEY:
        raise WeatherAPIError(
            "Server is missing OPENWEATHER_API_KEY. Add it to backend/.env "
            "(free key at https://home.openweathermap.org/users/sign_up)."
        )

    current_params = {"lat": lat, "lon": lon, "appid": OPENWEATHER_API_KEY, "units": "metric"}
    current_resp = requests.get(OWM_CURRENT_URL, params=current_params, timeout=10)
    if current_resp.status_code == 401:
        raise WeatherAPIError("OpenWeatherMap rejected the API key (401). Check your .env value.")
    current_resp.raise_for_status()
    current = current_resp.json()

    forecast_params = {"lat": lat, "lon": lon, "appid": OPENWEATHER_API_KEY, "units": "metric"}
    forecast_resp = requests.get(OWM_FORECAST_URL, params=forecast_params, timeout=10)
    forecast_resp.raise_for_status()
    forecast_raw = forecast_resp.json().get("list", [])

    # collapse 3-hour steps into one midday-ish reading per day, next 5 days
    daily = {}
    for entry in forecast_raw:
        date_str = entry["dt_txt"].split(" ")[0]
        hour = entry["dt_txt"].split(" ")[1]
        if date_str not in daily or hour == "12:00:00":
            daily[date_str] = {
                "date": date_str,
                "temp_c": entry["main"]["temp"],
                "condition": entry["weather"][0]["description"],
                "humidity_pct": entry["main"]["humidity"],
            }
    forecast_list = list(daily.values())[:5]

    return {
        "temperature_c": current["main"]["temp"],
        "feels_like_c": current["main"]["feels_like"],
        "humidity_pct": current["main"]["humidity"],
        "wind_speed_ms": current["wind"]["speed"],
        "condition": current["weather"][0]["description"],
        "forecast_json": json.dumps(forecast_list),
    }


def get_youtube_videos(location_name: str, max_results: int = 5):
    """Returns a short list of YouTube videos about the location. Empty list if no key set."""
    if not YOUTUBE_API_KEY:
        return {"available": False, "videos": [], "message": "YouTube feature disabled: no YOUTUBE_API_KEY set."}

    params = {
        "part": "snippet",
        "q": f"{location_name} travel guide",
        "type": "video",
        "maxResults": max_results,
        "key": YOUTUBE_API_KEY,
    }
    resp = requests.get(YOUTUBE_SEARCH_URL, params=params, timeout=10)
    if resp.status_code != 200:
        return {"available": False, "videos": [], "message": f"YouTube API error: {resp.status_code}"}

    items = resp.json().get("items", [])
    videos = [
        {
            "title": item["snippet"]["title"],
            "channel": item["snippet"]["channelTitle"],
            "video_id": item["id"]["videoId"],
            "url": f"https://www.youtube.com/watch?v={item['id']['videoId']}",
            "thumbnail": item["snippet"]["thumbnails"]["medium"]["url"],
        }
        for item in items
        if item.get("id", {}).get("videoId")
    ]
    return {"available": True, "videos": videos, "message": ""}


def get_country_fun_facts(country_code: str):
    """Bonus/creative API: REST Countries - population, capital, flag, region, etc."""
    if not country_code:
        return None
    try:
        resp = requests.get(RESTCOUNTRIES_URL.format(code=country_code), timeout=10)
        if resp.status_code != 200:
            return None
        data = resp.json()
        c = data[0] if isinstance(data, list) else data
        return {
            "common_name": c.get("name", {}).get("common"),
            "capital": (c.get("capital") or [None])[0],
            "region": c.get("region"),
            "subregion": c.get("subregion"),
            "population": c.get("population"),
            "flag_emoji": c.get("flag"),
            "flag_png": c.get("flags", {}).get("png"),
            "maps_google": c.get("maps", {}).get("googleMaps"),
        }
    except requests.RequestException:
        return None
