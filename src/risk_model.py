"""
risk_model.py — Compute airport risk, route risk, weather proxy, and trip risk.

B2C Risk Components (from spec):
  AirportTrafficRisk = weighted sum of centrality metrics (hub intensity proxy)
  RouteCongestionRisk = f(endpoint airport risks, route importance)
  WeatherRiskProxy = season/region heuristic (documented assumptions)
  TripRisk = weighted sum of above three components, normalized 0-1

  AirlineExposure = sum(RouteRisk for all routes operated by airline)

Weights are configurable; defaults chosen to emphasize betweenness
(structural importance) and degree (connectivity).
"""

import pandas as pd
import numpy as np

DEFAULT_AIRPORT_WEIGHTS = {
    "degree_centrality": 0.3,
    "betweenness_centrality": 0.5,
    "pagerank": 0.2,
}

DEFAULT_ROUTE_W1 = 0.5
DEFAULT_ROUTE_W2 = 0.5

DEFAULT_TRIP_WEIGHTS_5 = {
    "airport_traffic": 0.15,
    "route_congestion": 0.20,
    "weather": 0.15,
    "historical_delay": 0.40,
    "mechanical": 0.10,
}
DEFAULT_TRIP_WEIGHTS_3 = {
    "airport_traffic": 0.30,
    "route_congestion": 0.35,
    "weather": 0.25,
    "historical_delay": 0.0,
    "mechanical": 0.10,
}

SEASON_RISK = {
    "winter": 0.85,
    "spring": 0.40,
    "summer": 0.65,
    "fall": 0.30,
}

REGION_RISK = {
    "tropical": 0.55,
    "subtropical": 0.40,
    "temperate": 0.60,
    "high_latitude": 0.75,
}

MONTH_TO_SEASON = {
    1: "winter", 2: "winter", 3: "spring", 4: "spring",
    5: "spring", 6: "summer", 7: "summer", 8: "summer",
    9: "fall", 10: "fall", 11: "fall", 12: "winter",
}

WEATHER_VULNERABILITY = {
    "ORD": 1.45,
    "MDW": 1.40,
    "MSN": 1.50,
    "MSP": 1.40,
    "DTW": 1.35,
    "CLE": 1.35,
    "BUF": 1.45,
    "MKE": 1.40,
    "BOS": 1.40,
    "EWR": 1.35,
    "JFK": 1.30,
    "LGA": 1.30,
    "PHL": 1.30,
    "DCA": 1.25,
    "IAD": 1.25,
    "BWI": 1.25,
    "SEA": 1.35,
    "PDX": 1.30,
    "DEN": 1.35,
    "SLC": 1.30,
    "IAH": 1.25,
    "DFW": 1.25,
    "ATL": 1.20,
    "SFO": 1.25,
    "MIA": 1.05,
    "FLL": 1.05,
    "LAX": 1.05,
    "SAN": 1.00,
    "PHX": 1.05,
    "HNL": 1.00,
    "LAS": 1.05,
}

def compute_airport_risk(metrics_df, weights=None):
    """Compute a composite airport risk score.

    Parameters
    ----------
    metrics_df : pd.DataFrame
        Index = airport IATA, columns include centrality metrics (0-1 normalized).
    weights : dict, optional
        {metric_name: weight}. Must sum to 1.

    Returns
    -------
    pd.Series indexed by airport IATA, values in [0, 1].
    """
    if weights is None:
        weights = DEFAULT_AIRPORT_WEIGHTS

    risk = pd.Series(0.0, index=metrics_df.index)
    for metric, w in weights.items():
        if metric in metrics_df.columns:
            risk += w * metrics_df[metric]

    rmin, rmax = risk.min(), risk.max()
    if rmax > rmin:
        risk = (risk - rmin) / (rmax - rmin)
    else:
        risk[:] = 0.5

    risk.name = "airport_risk"
    return risk

def compute_route_risk(G, airport_risk, w1=DEFAULT_ROUTE_W1, w2=DEFAULT_ROUTE_W2):
    """Compute risk score for each route (edge) in the graph.

    Parameters
    ----------
    G : nx.Graph
        Aviation network.
    airport_risk : pd.Series
        Airport risk scores indexed by IATA code.
    w1, w2 : float
        Weights for source and destination airport risk.

    Returns
    -------
    pd.DataFrame with columns: src, dst, airlines, route_risk
    """
    rows = []
    for u, v, data in G.edges(data=True):
        r_u = airport_risk.get(u, 0.0)
        r_v = airport_risk.get(v, 0.0)
        route_risk = w1 * r_u + w2 * r_v
        airlines = data.get("airlines", set())
        rows.append({
            "src": u,
            "dst": v,
            "airlines": airlines,
            "route_risk": route_risk,
        })

    df = pd.DataFrame(rows)
    if len(df) > 0:
        rmin, rmax = df["route_risk"].min(), df["route_risk"].max()
        if rmax > rmin:
            df["route_risk"] = (df["route_risk"] - rmin) / (rmax - rmin)
        else:
            df["route_risk"] = 0.5
    return df

def compute_airline_exposure(route_risk_df):
    """Compute total risk exposure per airline.

    AirlineExposure = sum of RouteRisk for all routes operated by that airline.

    Parameters
    ----------
    route_risk_df : pd.DataFrame
        Output of compute_route_risk. Must have 'airlines' (set) and 'route_risk'.

    Returns
    -------
    pd.DataFrame with columns: airline, total_exposure, num_routes, avg_route_risk
        Sorted by total_exposure descending.
    """
    airline_data = {}
    for _, row in route_risk_df.iterrows():
        for airline in row["airlines"]:
            if airline not in airline_data:
                airline_data[airline] = {"total_exposure": 0.0, "num_routes": 0, "risks": []}
            airline_data[airline]["total_exposure"] += row["route_risk"]
            airline_data[airline]["num_routes"] += 1
            airline_data[airline]["risks"].append(row["route_risk"])

    records = []
    for airline, info in airline_data.items():
        records.append({
            "airline": airline,
            "total_exposure": info["total_exposure"],
            "num_routes": info["num_routes"],
            "avg_route_risk": np.mean(info["risks"]) if info["risks"] else 0.0,
        })

    df = pd.DataFrame(records)
    if len(df) > 0:
        df = df.sort_values("total_exposure", ascending=False).reset_index(drop=True)
    return df

def _classify_region(latitude):
    """Classify an airport's latitude into a weather-risk region band.

    Assumption: simple latitude-band proxy. Tropical belt between 23.5 N/S,
    subtropical 23.5-35, temperate 35-55, high-latitude 55+.
    Southern hemisphere treated symmetrically.
    """
    abs_lat = abs(latitude)
    if abs_lat <= 23.5:
        return "tropical"
    elif abs_lat <= 35:
        return "subtropical"
    elif abs_lat <= 55:
        return "temperate"
    else:
        return "high_latitude"

def weather_risk_proxy(origin_lat, dest_lat, month=None, season=None):
    """Compute a weather risk proxy score for a trip.

    Uses season + region heuristics. Both endpoints contribute.

    Parameters
    ----------
    origin_lat : float
        Latitude of origin airport.
    dest_lat : float
        Latitude of destination airport.
    month : int, optional
        Travel month (1-12). Overrides season if provided.
    season : str, optional
        One of 'winter', 'spring', 'summer', 'fall'. Used if month is None.

    Returns
    -------
    float in [0, 1] — weather risk proxy score.
    """
    if month is not None:
        season = MONTH_TO_SEASON.get(int(month), "summer")
    elif season is None:
        season = "summer"

    season_risk = SEASON_RISK.get(season, 0.5)

    origin_region = _classify_region(origin_lat)
    dest_region = _classify_region(dest_lat)
    region_risk = 0.5 * REGION_RISK[origin_region] + 0.5 * REGION_RISK[dest_region]

    weather = 0.6 * season_risk + 0.4 * region_risk
    return round(min(max(weather, 0.0), 1.0), 4)

def historical_delay_risk(origin, destination, delay_stats, month=None):
    """Compute historical delay risk from real flight data.

    Combines per-airport delay scores and per-route delay scores.
    If month is provided, uses month-specific airport stats when available.

    Parameters
    ----------
    origin, destination : str
        IATA codes.
    delay_stats : dict
        Output of compute_delay_stats(). Contains airport_stats, route_stats,
        airport_month_stats DataFrames.
    month : int, optional
        Travel month (1-12) for seasonal adjustment.

    Returns
    -------
    float in [0, 1] — historical delay risk score.
    """
    if delay_stats is None:
        return 0.5

    airport_stats = delay_stats["airport_stats"]
    route_stats = delay_stats["route_stats"]
    airport_month = delay_stats.get("airport_month_stats")

    origin_delay = airport_stats.loc[origin, "delay_score"] if origin in airport_stats.index else 0.5
    dest_delay = airport_stats.loc[destination, "delay_score"] if destination in airport_stats.index else 0.5
    airport_component = 0.5 * origin_delay + 0.5 * dest_delay

    route_match = route_stats[
        ((route_stats["origin"] == origin) & (route_stats["dest"] == destination))
        | ((route_stats["origin"] == destination) & (route_stats["dest"] == origin))
    ]
    if len(route_match) > 0:
        route_component = route_match["route_delay_score"].mean()
    else:
        route_component = airport_component

    monthly_adj = 1.0
    if month is not None and airport_month is not None:
        month_data = airport_month[
            (airport_month["iata"].isin([origin, destination]))
            & (airport_month["month"] == month)
        ]
        if len(month_data) > 0:
            month_pct_delayed = month_data["pct_delayed"].mean()
            global_pct_delayed = airport_month["pct_delayed"].mean()
            if global_pct_delayed > 0:
                monthly_adj = month_pct_delayed / global_pct_delayed
                monthly_adj = max(0.5, min(monthly_adj, 2.0))

    raw = 0.40 * route_component + 0.40 * airport_component + 0.20 * (airport_component * monthly_adj)
    return round(min(max(raw, 0.0), 1.0), 4)

def mechanical_risk(origin, destination, delay_stats):
    """Compute a mechanical/operational risk proxy from carrier delay data.

    Uses carrier_delay and late_aircraft_delay as proxies for mechanical
    issues, maintenance problems, and crew scheduling failures.

    Parameters
    ----------
    origin, destination : str
        IATA codes.
    delay_stats : dict or None
        Historical delay statistics with airport_stats DataFrame.

    Returns
    -------
    float in [0, 1] — mechanical/operational risk score.
    """
    if delay_stats is None:
        return 0.3

    airport_stats = delay_stats["airport_stats"]

    origin_carrier = airport_stats.loc[origin, "avg_carrier_delay"] if origin in airport_stats.index else 5.0
    dest_carrier = airport_stats.loc[destination, "avg_carrier_delay"] if destination in airport_stats.index else 5.0
    origin_late_ac = airport_stats.loc[origin, "avg_late_aircraft_delay"] if origin in airport_stats.index else 5.0
    dest_late_ac = airport_stats.loc[destination, "avg_late_aircraft_delay"] if destination in airport_stats.index else 5.0

    origin_mech = 0.5 * origin_carrier + 0.5 * origin_late_ac
    dest_mech = 0.5 * dest_carrier + 0.5 * dest_late_ac
    raw = 0.5 * origin_mech + 0.5 * dest_mech

    score = min(max(raw / 30.0, 0.0), 1.0)
    return round(score, 4)

def compute_trip_risk(G, airport_risk, origin, destination,
                      month=None, season=None, weights=None,
                      delay_stats=None,
                      congestion_overrides=None, weather_multiplier=1.0,
                      weather_risk_live=None):
    """Compute the composite TripRisk score for a specific trip.

    TripRisk = w1*AirportTrafficRisk + w2*RouteCongestionRisk
             + w3*WeatherRisk + w4*HistoricalDelayRisk + w5*MechanicalRisk

    When delay_stats is provided, uses 5-component weights (real data gets 40%).
    Otherwise falls back to 3-component weights.

    Weather can use live API data (weather_risk_live) or fall back to the
    seasonal/regional heuristic proxy.

    Parameters
    ----------
    G : nx.Graph
        Aviation network graph (nodes must have latitude/longitude attributes).
    airport_risk : pd.Series
        Airport risk scores indexed by IATA code (from compute_airport_risk).
    origin : str
        IATA code of origin airport.
    destination : str
        IATA code of destination airport.
    month : int, optional
        Travel month (1-12).
    season : str, optional
        Travel season if month not given.
    weights : dict, optional
        Override default TripRisk component weights.
    delay_stats : dict, optional
        Historical delay statistics from compute_delay_stats().
    congestion_overrides : dict, optional
        {airport_code: multiplier} — simulated congestion multipliers.
    weather_multiplier : float
        Scale factor for weather risk (for scenario simulation).
    weather_risk_live : dict, optional
        Output from weather_api.get_trip_weather(). If provided and live=True,
        uses real-time weather data instead of the heuristic proxy.

    Returns
    -------
    dict with keys:
        trip_risk : float (0-1 composite)
        airport_traffic_risk, route_congestion_risk, weather_risk,
        historical_delay_risk, mechanical_risk : float
        weather_source : str ('live' or 'heuristic')
        origin, destination, season, weights
    """
    if weights is None:
        weights = DEFAULT_TRIP_WEIGHTS_5 if delay_stats else DEFAULT_TRIP_WEIGHTS_3

    w_traffic = weights.get("airport_traffic", 0.15)
    w_congestion = weights.get("route_congestion", 0.20)
    w_weather = weights.get("weather", 0.15)
    w_delay = weights.get("historical_delay", 0.40)
    w_mech = weights.get("mechanical", 0.10)

    origin_risk = airport_risk.get(origin, 0.5)
    dest_risk = airport_risk.get(destination, 0.5)

    if congestion_overrides:
        if origin in congestion_overrides:
            origin_risk = min(origin_risk * congestion_overrides[origin], 1.0)
        if destination in congestion_overrides:
            dest_risk = min(dest_risk * congestion_overrides[destination], 1.0)

    airport_traffic_risk = 0.5 * origin_risk + 0.5 * dest_risk

    route_congestion = 0.5 * origin_risk + 0.5 * dest_risk

    if G.has_edge(origin, destination):
        edge_data = G.edges[origin, destination]
        num_airlines = len(edge_data.get("airlines", set()))
        airline_boost = min(num_airlines / 20.0, 1.0) * 0.3
        route_congestion = min(route_congestion + airline_boost, 1.0)

    weather_source = "heuristic"
    if weather_risk_live is not None and weather_risk_live.get("live", False):
        weather = weather_risk_live["combined_risk"]
        weather = min(weather * weather_multiplier, 1.0)
        weather_source = "historical_api"
    else:
        origin_lat = G.nodes[origin].get("latitude", 40.0) if origin in G.nodes else 40.0
        dest_lat = G.nodes[destination].get("latitude", 40.0) if destination in G.nodes else 40.0
        weather = weather_risk_proxy(origin_lat, dest_lat, month=month, season=season)
        weather = min(weather * weather_multiplier, 1.0)

    hist_delay = historical_delay_risk(origin, destination, delay_stats, month=month)

    mech_risk = mechanical_risk(origin, destination, delay_stats)

    if month is not None:
        season_str = MONTH_TO_SEASON.get(int(month), "unknown")
    else:
        season_str = season or "summer"

    trip_risk = (w_traffic * airport_traffic_risk
                 + w_congestion * route_congestion
                 + w_weather * weather
                 + w_delay * hist_delay
                 + w_mech * mech_risk)
    trip_risk = round(min(max(trip_risk, 0.0), 1.0), 4)

    return {
        "origin": origin,
        "destination": destination,
        "month": month,
        "season": season_str,
        "trip_risk": trip_risk,
        "airport_traffic_risk": round(airport_traffic_risk, 4),
        "route_congestion_risk": round(route_congestion, 4),
        "weather_risk": round(weather, 4),
        "historical_delay_risk": round(hist_delay, 4),
        "mechanical_risk": round(mech_risk, 4),
        "weather_source": weather_source,
        "weights": {
            "airport_traffic": w_traffic, "route_congestion": w_congestion,
            "weather": w_weather, "historical_delay": w_delay,
            "mechanical": w_mech,
        },
    }
