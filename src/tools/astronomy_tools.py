"""
Astronomy MCP Tools.
ISS-Tracking, Mondphasen, NASA APOD, Erdnahe Objekte, Exoplaneten,
Sonnenauf/-untergang und Weltraumwetter.
"""
import math
from datetime import datetime, date, timedelta, timezone
from typing import Any

import httpx

# NASA DEMO_KEY: 30 Anfragen/Stunde, 50/Tag -- ausreichend fuer MCP-Nutzung
NASA_API_KEY = "DEMO_KEY"
NASA_BASE = "https://api.nasa.gov"
ISS_API = "http://api.open-notify.org"
SUNRISE_API = "https://api.sunrise-sunset.org"
NOAA_SWPC = "https://services.swpc.noaa.gov"
EXOPLANET_API = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"


# --- Hilfsfunktionen ---

def _moon_phase(check_date: date) -> dict[str, Any]:
    """Berechnet Mondphase fuer ein gegebenes Datum (mathematisch, kein API)."""
    # Referenz-Neumond: 2000-01-06
    reference = date(2000, 1, 6)
    lunar_cycle = 29.53059  # Tage
    days_since = (check_date - reference).days
    phase_days = days_since % lunar_cycle

    if phase_days < 0:
        phase_days += lunar_cycle

    illumination = (1 - math.cos(2 * math.pi * phase_days / lunar_cycle)) / 2 * 100

    if phase_days < 1.85:
        phase_name = "New Moon"
        emoji = "🌑"
    elif phase_days < 7.38:
        phase_name = "Waxing Crescent"
        emoji = "🌒"
    elif phase_days < 9.22:
        phase_name = "First Quarter"
        emoji = "🌓"
    elif phase_days < 14.77:
        phase_name = "Waxing Gibbous"
        emoji = "🌔"
    elif phase_days < 16.61:
        phase_name = "Full Moon"
        emoji = "🌕"
    elif phase_days < 22.15:
        phase_name = "Waning Gibbous"
        emoji = "🌖"
    elif phase_days < 23.99:
        phase_name = "Last Quarter"
        emoji = "🌗"
    elif phase_days < 29.53:
        phase_name = "Waning Crescent"
        emoji = "🌘"
    else:
        phase_name = "New Moon"
        emoji = "🌑"

    # Naechster Vollmond / Neumond berechnen
    days_to_full = (14.77 - phase_days) % lunar_cycle
    days_to_new = (29.53 - phase_days) % lunar_cycle
    next_full = check_date + timedelta(days=days_to_full)
    next_new = check_date + timedelta(days=days_to_new)

    return {
        "date": check_date.isoformat(),
        "phase": phase_name,
        "emoji": emoji,
        "phase_day": round(phase_days, 1),
        "illumination_percent": round(illumination, 1),
        "next_full_moon": next_full.isoformat(),
        "next_new_moon": next_new.isoformat(),
        "lunar_cycle_days": lunar_cycle,
    }


# --- MCP Tools ---

async def tool_get_moon_phase(date_str: str = "") -> dict[str, Any]:
    """
    Get current moon phase or moon phase for a specific date.

    Args:
        date_str: Date in YYYY-MM-DD format (optional, defaults to today)

    Returns:
        Moon phase name, illumination percentage, emoji, and next full/new moon dates
    """
    if date_str:
        try:
            check_date = date.fromisoformat(date_str)
        except ValueError:
            return {"error": f"Ungültiges Datum: {date_str}. Format: YYYY-MM-DD"}
    else:
        check_date = date.today()

    return _moon_phase(check_date)


async def tool_track_iss(latitude: float = 0.0, longitude: float = 0.0) -> dict[str, Any]:
    """
    Track the International Space Station (ISS) current position and people aboard.

    Args:
        latitude: Your latitude to calculate ISS pass times (optional)
        longitude: Your longitude to calculate ISS pass times (optional)

    Returns:
        ISS current position (lat/lon), velocity, altitude, and astronauts aboard
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        # ISS Position
        pos_resp = await client.get(f"{ISS_API}/iss-now.json")
        pos_data = pos_resp.json()

        # Astronauten
        astro_resp = await client.get(f"{ISS_API}/astros.json")
        astro_data = astro_resp.json()

    iss_pos = pos_data.get("iss_position", {})
    iss_lat = float(iss_pos.get("latitude", 0))
    iss_lon = float(iss_pos.get("longitude", 0))

    # Himmelsrichtung berechnen
    def _get_hemisphere(lat: float, lon: float) -> str:
        ns = "N" if lat >= 0 else "S"
        ew = "E" if lon >= 0 else "W"
        return f"{abs(round(lat, 2))}°{ns}, {abs(round(lon, 2))}°{ew}"

    # Crew filtern (ISS-Crew)
    iss_crew = [a["name"] for a in astro_data.get("people", []) if a.get("craft") == "ISS"]

    result = {
        "timestamp": datetime.fromtimestamp(pos_data.get("timestamp", 0), tz=timezone.utc).isoformat(),
        "iss_position": {
            "latitude": round(iss_lat, 4),
            "longitude": round(iss_lon, 4),
            "formatted": _get_hemisphere(iss_lat, iss_lon),
        },
        "altitude_km": 408,
        "speed_kmh": 27600,
        "crew_count": len(iss_crew),
        "crew": iss_crew,
        "people_in_space_total": astro_data.get("number", 0),
        "all_people_in_space": [a["name"] for a in astro_data.get("people", [])],
    }

    # Entfernung zur eigenen Position berechnen
    if latitude != 0.0 or longitude != 0.0:
        # Haversine-Formel
        r = 6371
        lat1, lon1 = math.radians(latitude), math.radians(longitude)
        lat2, lon2 = math.radians(iss_lat), math.radians(iss_lon)
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        dist = 2 * r * math.asin(math.sqrt(a))
        result["distance_from_you_km"] = round(dist, 0)
        result["your_position"] = {"latitude": latitude, "longitude": longitude}

    return result


async def tool_get_astronomy_picture_of_day(date_str: str = "") -> dict[str, Any]:
    """
    Get NASA's Astronomy Picture of the Day (APOD).

    Args:
        date_str: Date in YYYY-MM-DD format (optional, defaults to today). Min date: 1995-06-16.

    Returns:
        Title, explanation, image URL, copyright, and media type
    """
    params: dict[str, str] = {"api_key": NASA_API_KEY}
    if date_str:
        params["date"] = date_str

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(f"{NASA_BASE}/planetary/apod", params=params)
        if resp.status_code == 429:
            return {"error": "NASA API Rate Limit erreicht. Versuche es in einer Stunde erneut."}
        if resp.status_code != 200:
            return {"error": f"NASA API Fehler: {resp.status_code}"}
        data = resp.json()

    return {
        "date": data.get("date", ""),
        "title": data.get("title", ""),
        "explanation": data.get("explanation", ""),
        "media_type": data.get("media_type", ""),
        "url": data.get("url", ""),
        "hdurl": data.get("hdurl", ""),
        "copyright": data.get("copyright", "NASA"),
        "service_version": data.get("service_version", ""),
    }


async def tool_get_near_earth_objects(start_date: str = "", end_date: str = "") -> dict[str, Any]:
    """
    Get near-Earth asteroids and comets approaching Earth (NASA NeoWs API).

    Args:
        start_date: Start date YYYY-MM-DD (optional, defaults to today)
        end_date: End date YYYY-MM-DD (optional, max 7 days after start_date)

    Returns:
        List of near-Earth objects with distance, velocity, size, and hazard classification
    """
    if not start_date:
        start_date = date.today().isoformat()
    if not end_date:
        end_date = (date.today() + timedelta(days=7)).isoformat()

    params = {
        "start_date": start_date,
        "end_date": end_date,
        "api_key": NASA_API_KEY,
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(f"{NASA_BASE}/neo/rest/v1/feed", params=params)
        if resp.status_code == 429:
            return {"error": "NASA API Rate Limit erreicht."}
        if resp.status_code != 200:
            return {"error": f"NASA NeoWs API Fehler: {resp.status_code}"}
        data = resp.json()

    neos = []
    for day_date, day_neos in data.get("near_earth_objects", {}).items():
        for neo in day_neos:
            approach = neo.get("close_approach_data", [{}])[0]
            diameter = neo.get("estimated_diameter", {}).get("kilometers", {})
            neos.append({
                "name": neo.get("name", ""),
                "nasa_id": neo.get("id", ""),
                "date": day_date,
                "close_approach_date": approach.get("close_approach_date", ""),
                "miss_distance_km": round(float(approach.get("miss_distance", {}).get("kilometers", 0))),
                "miss_distance_lunar": round(float(approach.get("miss_distance", {}).get("lunar", 0)), 2),
                "relative_velocity_kmh": round(float(approach.get("relative_velocity", {}).get("kilometers_per_hour", 0))),
                "diameter_min_km": round(float(diameter.get("estimated_diameter_min", 0)), 3),
                "diameter_max_km": round(float(diameter.get("estimated_diameter_max", 0)), 3),
                "is_potentially_hazardous": neo.get("is_potentially_hazardous_asteroid", False),
                "is_sentry_object": neo.get("is_sentry_object", False),
            })

    # Sortierung nach Annäherungsdatum, dann Entfernung
    neos.sort(key=lambda x: (x["close_approach_date"], x["miss_distance_km"]))

    hazardous = [n for n in neos if n["is_potentially_hazardous"]]

    return {
        "period": {"start": start_date, "end": end_date},
        "total_count": data.get("element_count", len(neos)),
        "potentially_hazardous_count": len(hazardous),
        "near_earth_objects": neos[:20],
        "source": "NASA NeoWs (Near Earth Object Web Service)",
    }


async def tool_get_sunrise_sunset(latitude: float, longitude: float, date_str: str = "") -> dict[str, Any]:
    """
    Get sunrise, sunset, solar noon, and day length for any location.

    Args:
        latitude: Latitude of the location (e.g. 52.52 for Berlin)
        longitude: Longitude of the location (e.g. 13.405 for Berlin)
        date_str: Date in YYYY-MM-DD format (optional, defaults to today)

    Returns:
        Sunrise, sunset, solar noon times (UTC), day length, and golden hour
    """
    params: dict[str, Any] = {
        "lat": latitude,
        "lng": longitude,
        "formatted": 0,
    }
    if date_str:
        params["date"] = date_str

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(f"{SUNRISE_API}/json", params=params)
        if resp.status_code != 200:
            return {"error": f"Sunrise-Sunset API Fehler: {resp.status_code}"}
        data = resp.json()

    if data.get("status") != "OK":
        return {"error": "Sunrise-Sunset API: Ungültige Koordinaten oder Datum"}

    results = data.get("results", {})
    return {
        "latitude": latitude,
        "longitude": longitude,
        "date": date_str or date.today().isoformat(),
        "sunrise_utc": results.get("sunrise", ""),
        "sunset_utc": results.get("sunset", ""),
        "solar_noon_utc": results.get("solar_noon", ""),
        "day_length_seconds": results.get("day_length", 0),
        "day_length_hours": round(results.get("day_length", 0) / 3600, 2),
        "civil_twilight_begin": results.get("civil_twilight_begin", ""),
        "civil_twilight_end": results.get("civil_twilight_end", ""),
        "nautical_twilight_begin": results.get("nautical_twilight_begin", ""),
        "nautical_twilight_end": results.get("nautical_twilight_end", ""),
        "astronomical_twilight_begin": results.get("astronomical_twilight_begin", ""),
        "astronomical_twilight_end": results.get("astronomical_twilight_end", ""),
        "source": "Sunrise-Sunset.org API",
    }


async def tool_get_space_weather() -> dict[str, Any]:
    """
    Get current space weather data: solar wind, geomagnetic storm index (Kp), solar flares.

    Returns:
        Current Kp-index, solar wind speed/density, geomagnetic activity level, and alerts
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        # Kp-Index (geomagnetische Aktivitaet)
        kp_resp = await client.get(f"{NOAA_SWPC}/products/noaa-planetary-k-index.json")
        kp_data = kp_resp.json() if kp_resp.status_code == 200 else []

        # Solar Wind
        sw_resp = await client.get(f"{NOAA_SWPC}/products/solar-wind/plasma-7-day.json")
        sw_data = sw_resp.json() if sw_resp.status_code == 200 else [[], []]

        # Warnungen
        alert_resp = await client.get(f"{NOAA_SWPC}/products/alerts.json")
        alert_data = alert_resp.json() if alert_resp.status_code == 200 else []

    # Aktuellen Kp-Wert holen (letzter Eintrag)
    current_kp = None
    kp_time = None
    if kp_data and len(kp_data) > 1:
        latest = kp_data[-1]
        kp_time = latest[0] if latest else None
        current_kp = float(latest[1]) if len(latest) > 1 and latest[1] not in ["-1", None] else None

    # Kp-Aktivitaetslevel bestimmen
    def _kp_level(kp: float | None) -> str:
        if kp is None:
            return "Unbekannt"
        if kp < 4:
            return "Ruhig (G0)"
        elif kp < 5:
            return "Leicht unruhig (G1-Schwelle)"
        elif kp < 6:
            return "Geringer Sturm (G1)"
        elif kp < 7:
            return "Moderater Sturm (G2)"
        elif kp < 8:
            return "Starker Sturm (G3)"
        elif kp < 9:
            return "Sehr starker Sturm (G4)"
        else:
            return "Extremer Sturm (G5)"

    # Solar Wind aktuell
    sw_current: dict[str, Any] = {}
    if sw_data and len(sw_data) > 1:
        header = sw_data[0]
        rows = sw_data[1:]
        if rows:
            last_row = rows[-1]
            for i, col in enumerate(header):
                if i < len(last_row):
                    sw_current[col] = last_row[i]

    # Aktive Warnungen
    active_alerts = []
    for alert in alert_data[:5]:
        if isinstance(alert, dict):
            active_alerts.append({
                "issue_time": alert.get("issue_time", ""),
                "message": alert.get("message", "")[:200],
            })

    return {
        "timestamp_utc": datetime.now(tz=timezone.utc).isoformat(),
        "geomagnetic_activity": {
            "kp_index": current_kp,
            "kp_time": kp_time,
            "activity_level": _kp_level(current_kp),
        },
        "solar_wind": {
            "speed_kms": sw_current.get("Speed", None),
            "density_protons_cm3": sw_current.get("Density", None),
            "temperature_K": sw_current.get("Temperature", None),
        },
        "active_alerts_count": len(alert_data),
        "recent_alerts": active_alerts,
        "source": "NOAA Space Weather Prediction Center (SWPC)",
        "aurora_visibility": "Possible at high latitudes" if (current_kp or 0) >= 5 else "Aurora at polar regions only",
    }


async def tool_search_exoplanets(
    planet_name: str = "",
    min_radius: float = 0.0,
    max_radius: float = 0.0,
    limit: int = 10,
) -> dict[str, Any]:
    """
    Search for exoplanets in the NASA Exoplanet Archive.

    Args:
        planet_name: Planet or host star name to search for (partial match)
        min_radius: Minimum planet radius in Earth radii (optional)
        max_radius: Maximum planet radius in Earth radii (optional)
        limit: Maximum number of results (default: 10, max: 50)

    Returns:
        List of exoplanets with host star, distance, radius, mass, and discovery method
    """
    limit = min(max(1, limit), 50)

    # NASA TAP Query aufbauen
    conditions = ["pl_rade IS NOT NULL"]
    if planet_name:
        safe_name = planet_name.replace("'", "").replace(";", "")[:50]
        conditions.append(f"(pl_name LIKE '%{safe_name}%' OR hostname LIKE '%{safe_name}%')")
    if min_radius > 0:
        conditions.append(f"pl_rade >= {min_radius}")
    if max_radius > 0:
        conditions.append(f"pl_rade <= {max_radius}")

    where_clause = " AND ".join(conditions)
    query = (
        f"SELECT pl_name,hostname,sy_dist,pl_rade,pl_masse,pl_orbper,discoverymethod,disc_year "
        f"FROM ps WHERE {where_clause} "
        f"ORDER BY disc_year DESC NULLS LAST "
        f"FETCH FIRST {limit} ROWS ONLY"
    )

    params = {"query": query, "format": "json"}

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(EXOPLANET_API, params=params)
        if resp.status_code != 200:
            return {"error": f"NASA Exoplanet Archive API Fehler: {resp.status_code}"}
        data = resp.json()

    planets = []
    for row in data:
        planets.append({
            "name": row.get("pl_name", ""),
            "host_star": row.get("hostname", ""),
            "distance_parsec": row.get("sy_dist"),
            "distance_lightyears": round(float(row["sy_dist"]) * 3.26156, 1) if row.get("sy_dist") else None,
            "radius_earth": row.get("pl_rade"),
            "mass_earth": row.get("pl_masse"),
            "orbital_period_days": row.get("pl_orbper"),
            "discovery_method": row.get("discoverymethod", ""),
            "discovery_year": row.get("disc_year"),
        })

    return {
        "total_found": len(planets),
        "query": {"name": planet_name, "min_radius": min_radius, "max_radius": max_radius},
        "exoplanets": planets,
        "source": "NASA Exoplanet Archive (exoplanetarchive.ipac.caltech.edu)",
        "note": "NASA Exoplanet Archive enthält 5800+ bestätigte Exoplaneten",
    }


async def tool_get_upcoming_events(year: int = 0, month: int = 0) -> dict[str, Any]:
    """
    Get upcoming astronomical events: moon phases, meteor showers, eclipses, solstices.

    Args:
        year: Year (optional, defaults to current year)
        month: Month 1-12 (optional, returns events for the whole month)

    Returns:
        List of upcoming astronomical events with dates and descriptions
    """
    if year == 0:
        year = date.today().year
    today = date.today()

    # Feste Ereignisse 2026 (hardcoded Kalender fuer 2026)
    events_2026 = [
        {"date": "2026-01-03", "type": "Meteor Shower", "name": "Quadrantids Peak", "description": "Strongest meteor shower, up to 120 meteors/hour at peak"},
        {"date": "2026-01-14", "type": "Moon Phase", "name": "Full Moon (Wolf Moon)", "description": "January full moon"},
        {"date": "2026-02-12", "type": "Moon Phase", "name": "Full Moon (Snow Moon)", "description": "February full moon"},
        {"date": "2026-03-20", "type": "Solstice/Equinox", "name": "Spring Equinox", "description": "Vernal equinox, day and night equal length"},
        {"date": "2026-04-17", "type": "Moon Phase", "name": "Full Moon (Pink Moon)", "description": "April full moon"},
        {"date": "2026-04-22", "type": "Meteor Shower", "name": "Lyrids Peak", "description": "Up to 20 meteors/hour"},
        {"date": "2026-05-06", "type": "Meteor Shower", "name": "Eta Aquarids Peak", "description": "Debris from Halley's Comet, up to 50 meteors/hour"},
        {"date": "2026-05-16", "type": "Moon Phase", "name": "Full Moon (Flower Moon)", "description": "May full moon"},
        {"date": "2026-06-21", "type": "Solstice/Equinox", "name": "Summer Solstice", "description": "Longest day of the year (Northern Hemisphere)"},
        {"date": "2026-07-28", "type": "Meteor Shower", "name": "Delta Aquarids Peak", "description": "Up to 20 meteors/hour"},
        {"date": "2026-08-11", "type": "Eclipse", "name": "Partial Solar Eclipse", "description": "Visible from Greenland, Iceland, northern Europe"},
        {"date": "2026-08-12", "type": "Meteor Shower", "name": "Perseids Peak", "description": "Best summer shower, up to 100 meteors/hour"},
        {"date": "2026-09-03", "type": "Eclipse", "name": "Total Lunar Eclipse", "description": "Visible from Americas, Europe, Africa"},
        {"date": "2026-09-23", "type": "Solstice/Equinox", "name": "Autumn Equinox", "description": "Equal day and night"},
        {"date": "2026-10-06", "type": "Moon Phase", "name": "Supermoon", "description": "Full moon at perigee — larger and brighter than usual"},
        {"date": "2026-10-21", "type": "Meteor Shower", "name": "Orionids Peak", "description": "Debris from Halley's Comet, up to 25 meteors/hour"},
        {"date": "2026-11-17", "type": "Meteor Shower", "name": "Leonids Peak", "description": "Fast meteors, up to 15/hour"},
        {"date": "2026-12-13", "type": "Meteor Shower", "name": "Geminids Peak", "description": "Best meteor shower of the year, up to 150 meteors/hour"},
        {"date": "2026-12-21", "type": "Solstice/Equinox", "name": "Winter Solstice", "description": "Shortest day of the year (Northern Hemisphere)"},
        {"date": "2026-12-21", "type": "Meteor Shower", "name": "Ursids Peak", "description": "Up to 10 meteors/hour"},
    ]

    events_2027 = [
        {"date": "2027-01-03", "type": "Meteor Shower", "name": "Quadrantids Peak 2027", "description": "Up to 120 meteors/hour"},
        {"date": "2027-03-20", "type": "Solstice/Equinox", "name": "Spring Equinox 2027", "description": "Vernal equinox"},
        {"date": "2027-06-21", "type": "Solstice/Equinox", "name": "Summer Solstice 2027", "description": "Longest day"},
        {"date": "2027-08-02", "type": "Eclipse", "name": "Total Solar Eclipse", "description": "Path crosses Spain and parts of Africa"},
    ]

    all_events = events_2026 + events_2027

    # Filtern nach Jahr und Monat
    filtered = []
    for event in all_events:
        event_date = date.fromisoformat(event["date"])
        if event_date.year != year:
            continue
        if month > 0 and event_date.month != month:
            continue
        if event_date >= today:
            filtered.append({**event, "days_until": (event_date - today).days})

    # Mondevents hinzufuegen (berechnet)
    if month > 0:
        start = date(year, month, 1)
        if month == 12:
            end = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            end = date(year, month + 1, 1) - timedelta(days=1)

        current = start
        while current <= end:
            phase = _moon_phase(current)
            if phase["phase"] in ("Full Moon", "New Moon", "First Quarter", "Last Quarter"):
                if abs(current.day - (current - timedelta(days=1)).day) >= 1:
                    phase_day = phase["phase_day"]
                    if (
                        (phase["phase"] == "New Moon" and phase_day < 1.85) or
                        (phase["phase"] == "First Quarter" and 7.38 <= phase_day < 9.22) or
                        (phase["phase"] == "Full Moon" and 14.77 <= phase_day < 16.61) or
                        (phase["phase"] == "Last Quarter" and 22.15 <= phase_day < 23.99)
                    ):
                        filtered.append({
                            "date": current.isoformat(),
                            "type": "Moon Phase",
                            "name": phase["phase"] + " " + phase["emoji"],
                            "description": f"Illumination: {phase['illumination_percent']}%",
                            "days_until": (current - today).days,
                        })
            current += timedelta(days=1)

    filtered.sort(key=lambda x: x["date"])

    return {
        "year": year,
        "month": month if month > 0 else None,
        "event_count": len(filtered),
        "events": filtered,
        "note": "Includes meteor showers, eclipses, solstices/equinoxes, and moon phases",
    }
