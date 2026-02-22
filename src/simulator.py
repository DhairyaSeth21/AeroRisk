"""
simulator.py — Disruption simulation and insurance proxy layer.

Disruption simulation:
  simulate_hub_outage(G, airport_code, route_risk_df) removes an airport
  and measures impact on connectivity and airline exposure.

Scenario simulation (B2C):
  simulate_congestion_spike(airport_code, multiplier) — increase congestion at a hub
  simulate_weather_shift(multiplier) — increase weather risk globally
  Both return TripRisk + premium before/after.

Insurance proxy (NOT real contracts):
  Premium(route) = base_premium * (1 + alpha * RouteRisk)
  Payout = severity_multiplier * sum(RouteRisk of affected routes)

  Severity levels:
    minor = 0.5
    major = 1.0
    catastrophic = 2.0
"""

import networkx as nx
import pandas as pd
import numpy as np

from src.risk_model import compute_trip_risk
from src.pricing import premium_quote, actuarial_premium
from src.ml_model import predict_disruption

SEVERITY_MULTIPLIERS = {
    "minor": 0.5,
    "major": 1.0,
    "catastrophic": 2.0,
}

def simulate_hub_outage(G, airport_code, route_risk_df):
    """Simulate the removal of a hub airport and measure network impact.

    Parameters
    ----------
    G : nx.Graph
        Original aviation network (NOT modified in place).
    airport_code : str
        IATA code of the airport to remove.
    route_risk_df : pd.DataFrame
        Route risk data with columns: src, dst, airlines, route_risk.

    Returns
    -------
    dict with keys:
        - airport: the removed airport code
        - routes_before: total edges before
        - routes_after: total edges after
        - routes_removed: count of removed edges
        - pct_routes_removed: percentage
        - largest_component_before: size before
        - largest_component_after: size after
        - num_components_before: number of connected components before
        - num_components_after: number of connected components after
        - airline_impact: DataFrame with per-airline impact
    """
    if airport_code not in G.nodes():
        raise ValueError(f"Airport '{airport_code}' not found in graph")

    routes_before = G.number_of_edges()
    components_before = list(nx.connected_components(G))
    largest_before = max(len(c) for c in components_before) if components_before else 0
    num_comp_before = len(components_before)

    affected_routes = route_risk_df[
        (route_risk_df["src"] == airport_code) | (route_risk_df["dst"] == airport_code)
    ]

    G_damaged = G.copy()
    G_damaged.remove_node(airport_code)

    routes_after = G_damaged.number_of_edges()
    components_after = list(nx.connected_components(G_damaged))
    largest_after = max(len(c) for c in components_after) if components_after else 0
    num_comp_after = len(components_after)

    routes_removed = routes_before - routes_after
    pct_removed = (routes_removed / routes_before * 100) if routes_before > 0 else 0.0

    airline_impact = _compute_airline_impact(affected_routes)

    return {
        "airport": airport_code,
        "routes_before": routes_before,
        "routes_after": routes_after,
        "routes_removed": routes_removed,
        "pct_routes_removed": round(pct_removed, 2),
        "largest_component_before": largest_before,
        "largest_component_after": largest_after,
        "num_components_before": num_comp_before,
        "num_components_after": num_comp_after,
        "airline_impact": airline_impact,
    }

def _compute_airline_impact(affected_routes_df):
    """Compute per-airline route loss and exposure loss from a disruption.

    Parameters
    ----------
    affected_routes_df : pd.DataFrame
        Subset of route_risk_df for affected routes.

    Returns
    -------
    pd.DataFrame with columns: airline, routes_lost, exposure_lost
    """
    airline_data = {}
    for _, row in affected_routes_df.iterrows():
        for airline in row["airlines"]:
            if airline not in airline_data:
                airline_data[airline] = {"routes_lost": 0, "exposure_lost": 0.0}
            airline_data[airline]["routes_lost"] += 1
            airline_data[airline]["exposure_lost"] += row["route_risk"]

    records = [{"airline": a, **d} for a, d in airline_data.items()]
    df = pd.DataFrame(records)
    if len(df) > 0:
        df = df.sort_values("exposure_lost", ascending=False).reset_index(drop=True)
    return df

def compute_route_premiums(route_risk_df, base_premium=10000.0, alpha=2.0):
    """Estimate insurance premium per route.

    Premium(route) = base_premium * (1 + alpha * RouteRisk)

    Parameters
    ----------
    route_risk_df : pd.DataFrame
        Must have column 'route_risk'.
    base_premium : float
        Base premium in arbitrary monetary units.
    alpha : float
        Risk sensitivity multiplier.

    Returns
    -------
    pd.DataFrame — copy of route_risk_df with added 'premium' column.
    """
    df = route_risk_df.copy()
    df["premium"] = base_premium * (1 + alpha * df["route_risk"])
    return df

def estimate_disruption_payout(affected_routes_df, severity="major", base_payout=100000.0):
    """Estimate total insurance payout for a disruption event.

    Payout = severity_multiplier * sum(RouteRisk of affected routes) * base_payout

    Parameters
    ----------
    affected_routes_df : pd.DataFrame
        Routes impacted by disruption. Must have 'route_risk' column.
    severity : str
        One of 'minor', 'major', 'catastrophic'.
    base_payout : float
        Base payout scaling factor in arbitrary monetary units.

    Returns
    -------
    dict with keys: severity, multiplier, total_risk, estimated_payout,
                    num_affected_routes
    """
    multiplier = SEVERITY_MULTIPLIERS.get(severity, 1.0)
    total_risk = affected_routes_df["route_risk"].sum() if len(affected_routes_df) > 0 else 0.0
    payout = multiplier * total_risk * base_payout

    return {
        "severity": severity,
        "multiplier": multiplier,
        "total_risk_sum": round(total_risk, 4),
        "estimated_payout": round(payout, 2),
        "num_affected_routes": len(affected_routes_df),
    }

def simulate_and_price(G, airport_code, route_risk_df, severity="major",
                       base_payout=100000.0):
    """Run hub outage simulation AND compute insurance payout estimate.

    Convenience function combining simulate_hub_outage + estimate_disruption_payout.

    Parameters
    ----------
    G : nx.Graph
    airport_code : str
    route_risk_df : pd.DataFrame
    severity : str
    base_payout : float

    Returns
    -------
    dict with simulation results and payout estimate.
    """
    sim = simulate_hub_outage(G, airport_code, route_risk_df)

    affected = route_risk_df[
        (route_risk_df["src"] == airport_code) | (route_risk_df["dst"] == airport_code)
    ]
    payout = estimate_disruption_payout(affected, severity=severity, base_payout=base_payout)

    sim["insurance_payout"] = payout
    return sim

def simulate_congestion_spike(G, airport_risk, origin, destination,
                              congested_airport, multiplier=1.5,
                              month=None, season=None,
                              delay_stats=None,
                              weather_risk_live=None,
                              metrics_df=None, ml_models=None,
                              base_price=50.0, alpha=2.0):
    """Simulate a congestion spike at a specific airport and show premium delta.

    Uses the full actuarial pricing pipeline when metrics_df/ml_models are
    provided; falls back to legacy premium_quote otherwise.

    Parameters
    ----------
    G : nx.Graph
    airport_risk : pd.Series
        Baseline airport risk scores.
    origin, destination : str
        Trip endpoints (IATA codes).
    congested_airport : str
        Airport experiencing congestion spike.
    multiplier : float
        How much to multiply that airport's risk (e.g. 1.5 = 50% increase).
    month : int, optional
    season : str, optional
    delay_stats : dict, optional
        Historical delay statistics.
    weather_risk_live : dict, optional
        Output from get_trip_weather(). Passed through to compute_trip_risk
        so scenario baseline matches the quote exactly.
    metrics_df : pd.DataFrame, optional
        Network centrality metrics for actuarial pricing.
    ml_models : dict, optional
        ML models for actuarial pricing.
    base_price : float
    alpha : float

    Returns
    -------
    dict with before/after TripRisk, premiums, and delta.
    """
    before = compute_trip_risk(G, airport_risk, origin, destination,
                               month=month, season=season, delay_stats=delay_stats,
                               weather_risk_live=weather_risk_live)

    overrides = {congested_airport: multiplier}
    after = compute_trip_risk(G, airport_risk, origin, destination,
                              month=month, season=season, delay_stats=delay_stats,
                              weather_risk_live=weather_risk_live,
                              congestion_overrides=overrides)

    def _price(trip_result):
        if metrics_df is not None:
            ml_pred = None
            if ml_models is not None and delay_stats is not None:
                route_stats = delay_stats["route_stats"]
                route_match = route_stats[
                    ((route_stats["origin"] == origin) & (route_stats["dest"] == destination))
                    | ((route_stats["origin"] == destination) & (route_stats["dest"] == origin))
                ]
                dist = route_match["avg_distance"].mean() if len(route_match) > 0 else 1000.0
                ml_pred = predict_disruption(
                    ml_models, origin, destination, month or 1, dist,
                    delay_stats, metrics_df,
                )
            act = actuarial_premium(
                trip_result, delay_stats=delay_stats,
                weather_risk_live=weather_risk_live, metrics_df=metrics_df,
                ml_prediction=ml_pred,
            )
            return act["premium"]
        return premium_quote(before, base_price=base_price, alpha=alpha)["premium"]

    premium_before_val = _price(before)
    premium_after_val = _price(after)

    return {
        "scenario": "congestion_spike",
        "congested_airport": congested_airport,
        "multiplier": multiplier,
        "before": {
            "trip_risk": before["trip_risk"],
            "premium": premium_before_val,
            "breakdown": {
                "airport_traffic": before["airport_traffic_risk"],
                "route_congestion": before["route_congestion_risk"],
                "weather": before["weather_risk"],
                "historical_delay": before.get("historical_delay_risk", 0.0),
                "mechanical": before.get("mechanical_risk", 0.0),
            },
        },
        "after": {
            "trip_risk": after["trip_risk"],
            "premium": premium_after_val,
            "breakdown": {
                "airport_traffic": after["airport_traffic_risk"],
                "route_congestion": after["route_congestion_risk"],
                "weather": after["weather_risk"],
                "historical_delay": after.get("historical_delay_risk", 0.0),
                "mechanical": after.get("mechanical_risk", 0.0),
            },
        },
        "delta": {
            "trip_risk_delta": round(after["trip_risk"] - before["trip_risk"], 4),
            "premium_delta": round(premium_after_val - premium_before_val, 2),
            "premium_pct_change": round(
                (premium_after_val - premium_before_val)
                / premium_before_val * 100, 2
            ) if premium_before_val > 0 else 0.0,
        },
    }

def simulate_weather_shift(G, airport_risk, origin, destination,
                           weather_multiplier=1.5,
                           month=None, season=None,
                           delay_stats=None,
                           weather_risk_live=None,
                           metrics_df=None, ml_models=None,
                           base_price=50.0, alpha=2.0):
    """Simulate increased weather risk and show premium delta.

    Uses the full actuarial pricing pipeline when metrics_df/ml_models are
    provided; falls back to legacy premium_quote otherwise.

    Parameters
    ----------
    G : nx.Graph
    airport_risk : pd.Series
    origin, destination : str
    weather_multiplier : float
        Scale factor for weather risk (e.g. 1.5 = 50% worse weather).
    month : int, optional
    season : str, optional
    delay_stats : dict, optional
        Historical delay statistics.
    weather_risk_live : dict, optional
        Output from get_trip_weather(). Passed through to compute_trip_risk
        so scenario baseline matches the quote exactly.
    metrics_df : pd.DataFrame, optional
        Network centrality metrics for actuarial pricing.
    ml_models : dict, optional
        ML models for actuarial pricing.
    base_price : float
    alpha : float

    Returns
    -------
    dict with before/after TripRisk, premiums, and delta.
    """
    before = compute_trip_risk(G, airport_risk, origin, destination,
                               month=month, season=season, delay_stats=delay_stats,
                               weather_risk_live=weather_risk_live)

    after = compute_trip_risk(G, airport_risk, origin, destination,
                              month=month, season=season, delay_stats=delay_stats,
                              weather_risk_live=weather_risk_live,
                              weather_multiplier=weather_multiplier)

    def _price(trip_result):
        if metrics_df is not None:
            ml_pred = None
            if ml_models is not None and delay_stats is not None:
                route_stats = delay_stats["route_stats"]
                route_match = route_stats[
                    ((route_stats["origin"] == origin) & (route_stats["dest"] == destination))
                    | ((route_stats["origin"] == destination) & (route_stats["dest"] == origin))
                ]
                dist = route_match["avg_distance"].mean() if len(route_match) > 0 else 1000.0
                ml_pred = predict_disruption(
                    ml_models, origin, destination, month or 1, dist,
                    delay_stats, metrics_df,
                )
            act = actuarial_premium(
                trip_result, delay_stats=delay_stats,
                weather_risk_live=weather_risk_live, metrics_df=metrics_df,
                ml_prediction=ml_pred,
            )
            return act["premium"]
        return premium_quote(before, base_price=base_price, alpha=alpha)["premium"]

    premium_before_val = _price(before)
    premium_after_val = _price(after)

    return {
        "scenario": "weather_shift",
        "weather_multiplier": weather_multiplier,
        "before": {
            "trip_risk": before["trip_risk"],
            "premium": premium_before_val,
            "breakdown": {
                "airport_traffic": before["airport_traffic_risk"],
                "route_congestion": before["route_congestion_risk"],
                "weather": before["weather_risk"],
                "historical_delay": before.get("historical_delay_risk", 0.0),
                "mechanical": before.get("mechanical_risk", 0.0),
            },
        },
        "after": {
            "trip_risk": after["trip_risk"],
            "premium": premium_after_val,
            "breakdown": {
                "airport_traffic": after["airport_traffic_risk"],
                "route_congestion": after["route_congestion_risk"],
                "weather": after["weather_risk"],
                "historical_delay": after.get("historical_delay_risk", 0.0),
                "mechanical": after.get("mechanical_risk", 0.0),
            },
        },
        "delta": {
            "trip_risk_delta": round(after["trip_risk"] - before["trip_risk"], 4),
            "premium_delta": round(premium_after_val - premium_before_val, 2),
            "premium_pct_change": round(
                (premium_after_val - premium_before_val)
                / premium_before_val * 100, 2
            ) if premium_before_val > 0 else 0.0,
        },
    }
