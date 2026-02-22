"""
weather_api.py — Historical monthly weather data via Open-Meteo Archive API.

Fetches historical daily weather for airport coordinates and en-route waypoints,
aggregates to monthly averages, and computes a weather disruption risk score.

Uses Open-Meteo Historical Weather API (free, no API key):
  https://archive-api.open-meteo.com/v1/archive

Weather risk is computed from monthly climate profile (not today's snapshot):
  - Average temperature → de-icing / heat risk
  - Precipitation days + total → rain/storm disruption
  - Snowfall days + total → snow/ice disruption
  - Wind speed max → crosswind / windshear risk
  - WMO weather code distribution → severe weather frequency

En-route weather:
  - Samples waypoints along the great-circle route
  - Worst weather along the corridor drives the risk
  - En-route storms affect flights even if endpoints are clear
"""

import urllib.request
import urllib.error
import json
import math

ARCHIVE_URL = (
    "https://archive-api.open-meteo.com/v1/archive?"
    "latitude={lat}&longitude={lon}"
    "&start_date={start}&end_date={end}"
    "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,"
    "snowfall_sum,wind_speed_10m_max,wind_gusts_10m_max,weather_code"
    "&timezone=auto"
)

HIST_YEAR = 2024

NUM_WAYPOINTS = 3


WMO_SEVERITY = {
    0: 0.00, 1: 0.02, 2: 0.05, 3: 0.08,
    45: 0.25, 48: 0.40,
    51: 0.10, 53: 0.15, 55: 0.20, 56: 0.35, 57: 0.50,
    61: 0.15, 63: 0.25, 65: 0.40, 66: 0.50, 67: 0.70,
    71: 0.30, 73: 0.50, 75: 0.75, 77: 0.45,
    80: 0.20, 81: 0.35, 82: 0.55, 85: 0.45, 86: 0.65,
    95: 0.80, 96: 0.90, 99: 1.00,
}

SEVERE_CODES = {65, 66, 67, 73, 75, 82, 85, 86, 95, 96, 99}


def _month_date_range(month, year=HIST_YEAR):
    """Return (start_date, end_date) strings for a given month."""
    import calendar
    last_day = calendar.monthrange(year, month)[1]
    start = f"{year}-{month:02d}-01"
    end = f"{year}-{month:02d}-{last_day:02d}"
    return start, end


def fetch_monthly_weather(lat, lon, month, year=HIST_YEAR, timeout=8):
    """Fetch historical daily weather for a specific month at a location.

    Parameters
    ----------
    lat, lon : float
        Coordinates.
    month : int
        Month (1-12).
    year : int
        Year to pull from.
    timeout : int
        Request timeout in seconds.

    Returns
    -------
    dict with aggregated monthly statistics, or None on failure.
    """
    start, end = _month_date_range(month, year)
    url = ARCHIVE_URL.format(lat=round(lat, 4), lon=round(lon, 4),
                              start=start, end=end)

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AeroRisk/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        daily = data.get("daily", {})
        if not daily or not daily.get("time"):
            return None

        n_days = len(daily["time"])
        temp_max = daily.get("temperature_2m_max", [])
        temp_min = daily.get("temperature_2m_min", [])
        precip = daily.get("precipitation_sum", [])
        snow = daily.get("snowfall_sum", [])
        wind_max = daily.get("wind_speed_10m_max", [])
        wind_gust = daily.get("wind_gusts_10m_max", [])
        wmo_codes = daily.get("weather_code", [])

        def safe_avg(lst):
            vals = [v for v in lst if v is not None]
            return sum(vals) / len(vals) if vals else 0.0

        def safe_max(lst):
            vals = [v for v in lst if v is not None]
            return max(vals) if vals else 0.0

        def safe_sum(lst):
            return sum(v for v in lst if v is not None)

        severe_days = sum(1 for c in wmo_codes if c in SEVERE_CODES)
        precip_days = sum(1 for p in precip if p is not None and p > 1.0)
        snow_days = sum(1 for s in snow if s is not None and s > 0.5)
        freezing_days = sum(1 for t in temp_min if t is not None and t <= 0)

        return {
            "avg_temp_max": round(safe_avg(temp_max), 1),
            "avg_temp_min": round(safe_avg(temp_min), 1),
            "avg_temp": round((safe_avg(temp_max) + safe_avg(temp_min)) / 2, 1),
            "total_precip_mm": round(safe_sum(precip), 1),
            "total_snowfall_cm": round(safe_sum(snow), 1),
            "max_wind_kmh": round(safe_max(wind_max), 1),
            "max_gust_kmh": round(safe_max(wind_gust), 1),
            "avg_wind_max_kmh": round(safe_avg(wind_max), 1),
            "precip_days": precip_days,
            "snow_days": snow_days,
            "freezing_days": freezing_days,
            "severe_weather_days": severe_days,
            "n_days": n_days,
            "lat": lat,
            "lon": lon,
            "month": month,
            "success": True,
        }

    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError,
            TimeoutError, OSError):
        return None


def compute_weather_risk_from_monthly(monthly_data):
    """Compute aviation weather disruption risk from monthly historical data.

    Factors:
      1. Severe weather frequency (storms, heavy snow, freezing rain days)
      2. Snow/ice risk (total snowfall + freezing days → de-icing delays)
      3. Wind risk (max wind speed during the month)
      4. Precipitation frequency (rain days → general disruption)
      5. Temperature extremes (freezing / extreme heat)

    Parameters
    ----------
    monthly_data : dict
        Output of fetch_monthly_weather().

    Returns
    -------
    dict with risk_score (0-1) and component breakdown.
    """
    if monthly_data is None:
        return {"risk_score": 0.4, "components": {}, "source": "fallback", "live": False}

    n = max(monthly_data["n_days"], 1)

    severe_frac = monthly_data["severe_weather_days"] / n
    severe_risk = min(severe_frac * 5.0, 1.0)

    snow_cm = monthly_data["total_snowfall_cm"]
    freezing_days = monthly_data["freezing_days"]
    snow_risk = min(snow_cm / 50.0, 1.0)
    ice_risk = min(freezing_days / n, 1.0)
    snow_ice_risk = 0.6 * snow_risk + 0.4 * ice_risk

    max_gust = monthly_data["max_gust_kmh"]
    avg_wind = monthly_data["avg_wind_max_kmh"]
    wind_risk = min(max(avg_wind - 25, 0) / 40.0, 1.0)
    gust_risk = min(max(max_gust - 50, 0) / 50.0, 1.0)
    combined_wind = 0.5 * wind_risk + 0.5 * gust_risk

    precip_frac = monthly_data["precip_days"] / n
    precip_risk = min(precip_frac * 2.0, 1.0)

    avg_temp = monthly_data["avg_temp"]
    if avg_temp <= -10:
        temp_risk = 0.7
    elif avg_temp <= 0:
        temp_risk = 0.4
    elif avg_temp >= 40:
        temp_risk = 0.5
    elif avg_temp >= 35:
        temp_risk = 0.2
    else:
        temp_risk = 0.0

    composite = (
        0.30 * severe_risk
        + 0.25 * snow_ice_risk
        + 0.20 * combined_wind
        + 0.15 * precip_risk
        + 0.10 * temp_risk
    )
    composite = round(min(max(composite, 0.0), 1.0), 4)

    conditions = _describe_monthly(monthly_data)

    return {
        "risk_score": composite,
        "components": {
            "severe_weather": round(severe_risk, 4),
            "snow_ice": round(snow_ice_risk, 4),
            "wind": round(combined_wind, 4),
            "precipitation": round(precip_risk, 4),
            "temperature": round(temp_risk, 4),
        },
        "conditions": conditions,
        "source": "historical_api",
        "live": True,
        "month": monthly_data["month"],
        "avg_temp": monthly_data["avg_temp"],
        "snow_days": monthly_data["snow_days"],
        "severe_days": monthly_data["severe_weather_days"],
    }


def _describe_monthly(m):
    """Generate human-readable monthly weather summary."""
    parts = []
    parts.append(f"Avg {m['avg_temp']}°C")
    if m["snow_days"] > 0:
        parts.append(f"{m['total_snowfall_cm']:.0f}cm snow/{m['snow_days']}d")
    if m["precip_days"] > 5:
        parts.append(f"{m['precip_days']} rain days")
    if m["severe_weather_days"] > 0:
        parts.append(f"{m['severe_weather_days']} severe days")
    if m["max_gust_kmh"] > 50:
        parts.append(f"Gusts {m['max_gust_kmh']:.0f}km/h")
    if m["freezing_days"] > 5:
        parts.append(f"{m['freezing_days']} freezing days")
    return " | ".join(parts)


def _great_circle_waypoints(lat1, lon1, lat2, lon2, n_points=NUM_WAYPOINTS):
    """Sample n_points along the great-circle path between two coordinates.

    Returns list of (lat, lon) tuples at evenly spaced intervals (excluding endpoints).
    """
    lat1_r, lon1_r = math.radians(lat1), math.radians(lon1)
    lat2_r, lon2_r = math.radians(lat2), math.radians(lon2)

    waypoints = []
    for i in range(1, n_points + 1):
        f = i / (n_points + 1)

        d = math.acos(
            min(1.0, max(-1.0,
                math.sin(lat1_r) * math.sin(lat2_r)
                + math.cos(lat1_r) * math.cos(lat2_r) * math.cos(lon2_r - lon1_r)
            ))
        )
        if d < 1e-10:
            waypoints.append(((lat1 + lat2) / 2, (lon1 + lon2) / 2))
            continue

        a = math.sin((1 - f) * d) / math.sin(d)
        b = math.sin(f * d) / math.sin(d)

        x = a * math.cos(lat1_r) * math.cos(lon1_r) + b * math.cos(lat2_r) * math.cos(lon2_r)
        y = a * math.cos(lat1_r) * math.sin(lon1_r) + b * math.cos(lat2_r) * math.sin(lon2_r)
        z = a * math.sin(lat1_r) + b * math.sin(lat2_r)

        lat_wp = math.degrees(math.atan2(z, math.sqrt(x * x + y * y)))
        lon_wp = math.degrees(math.atan2(y, x))
        waypoints.append((round(lat_wp, 4), round(lon_wp, 4)))

    return waypoints


def get_trip_weather(G, origin, destination, month=None):
    """Fetch historical monthly weather for origin, destination, and en-route.

    Uses the Open-Meteo Historical Archive API to get the average weather
    conditions for the requested travel month. Also samples waypoints along
    the great-circle route to capture en-route weather risk.

    Parameters
    ----------
    G : nx.Graph
        Aviation network (nodes have latitude/longitude attributes).
    origin, destination : str
        IATA codes.
    month : int, optional
        Travel month (1-12). Defaults to 1 (January).

    Returns
    -------
    dict with keys:
        origin_weather : dict (monthly weather + risk)
        destination_weather : dict (monthly weather + risk)
        enroute_weather : list of dicts (waypoint weather + risk)
        combined_risk : float (0-1, worst-of origin/dest/enroute)
        live : bool (True if API data was used)
    """
    if month is None:
        month = 1

    origin_lat = G.nodes[origin].get("latitude", 40.0) if origin in G.nodes else 40.0
    origin_lon = G.nodes[origin].get("longitude", -95.0) if origin in G.nodes else -95.0
    dest_lat = G.nodes[destination].get("latitude", 40.0) if destination in G.nodes else 40.0
    dest_lon = G.nodes[destination].get("longitude", -95.0) if destination in G.nodes else -95.0

    print(f"    Pulling {HIST_YEAR} month-{month} weather for {origin}, {destination}, + {NUM_WAYPOINTS} en-route points...")
    origin_monthly = fetch_monthly_weather(origin_lat, origin_lon, month)
    dest_monthly = fetch_monthly_weather(dest_lat, dest_lon, month)

    origin_risk = compute_weather_risk_from_monthly(origin_monthly)
    dest_risk = compute_weather_risk_from_monthly(dest_monthly)

    waypoints = _great_circle_waypoints(origin_lat, origin_lon, dest_lat, dest_lon)
    enroute_risks = []
    for wp_lat, wp_lon in waypoints:
        wp_monthly = fetch_monthly_weather(wp_lat, wp_lon, month)
        wp_risk = compute_weather_risk_from_monthly(wp_monthly)
        enroute_risks.append({
            "lat": wp_lat, "lon": wp_lon,
            "risk": wp_risk,
        })

    all_risks = [origin_risk["risk_score"], dest_risk["risk_score"]]
    all_risks.extend(r["risk"]["risk_score"] for r in enroute_risks)

    max_enroute = max((r["risk"]["risk_score"] for r in enroute_risks), default=0.0)
    endpoint_risk = 0.55 * origin_risk["risk_score"] + 0.45 * dest_risk["risk_score"]

    combined = 0.40 * endpoint_risk + 0.60 * max_enroute
    combined = round(min(max(combined, 0.0), 1.0), 4)

    live = origin_risk.get("live", False) or dest_risk.get("live", False)

    return {
        "origin_weather": {
            "airport": origin,
            "risk": origin_risk,
            "monthly": origin_monthly,
        },
        "destination_weather": {
            "airport": destination,
            "risk": dest_risk,
            "monthly": dest_monthly,
        },
        "enroute_weather": enroute_risks,
        "combined_risk": combined,
        "max_enroute_risk": round(max_enroute, 4),
        "live": live,
        "month": month,
    }

