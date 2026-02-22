"""
quote.py — Single-call trip quote with full audit trail.

Combines all pipeline steps into one function that returns an
explainable, reproducible dict. Used by Streamlit UI and golden tests.

Frozen interface — do not change return keys without updating tests.
"""

from src.risk_model import compute_trip_risk
from src.pricing import actuarial_premium
from src.weather_api import get_trip_weather
from src.ml_model import predict_disruption
from src.ticket_price_api import fetch_live_ticket_price

def explain_trip_quote(G, airport_risk, origin, destination, month,
                       delay_stats, metrics_df, ml_models,
                       congestion_overrides=None, weather_multiplier=None,
                       weather_data_override=None):
    """Compute a fully-explained insurance quote for any airport pair.

    Parameters
    ----------
    G : nx.Graph
        Aviation network graph.
    airport_risk : pd.Series
        Airport risk scores from compute_airport_risk().
    origin, destination : str
        IATA codes.
    month : int
        Travel month (1-12).
    delay_stats : dict
        Output of compute_delay_stats().
    metrics_df : pd.DataFrame
        Network centrality metrics.
    ml_models : dict or None
        Output of train_models() / load_models().
    congestion_overrides : dict, optional
        {airport_code: multiplier} for scenario simulation.
    weather_multiplier : float, optional
        Scale factor for weather risk component (e.g. 1.5 = 50% worse).
    weather_data_override : dict, optional
        Pre-fetched weather data. Skips API call if provided (for scenario
        consistency — baseline and scenario share the same weather fetch).

    Returns
    -------
    dict with full audit trail:
        triprisk : float
        components : dict (airport_traffic, route_congestion, weather,
                          historical_delay, mechanical)
        weights : dict
        weather_source : str
        weather_data : dict (raw weather API response)
        p_severe_delay : float (ML base)
        p_cancel : float (ML base)
        p_claim_base : float (inclusion-exclusion, before weather boost)
        weather_boost : float (multiplier applied)
        p_claim_final : float (after weather boost)
        expected_delay_min : float
        expected_payout : float
        expected_loss : float
        technical_premium : float (before bounds)
        final_premium : float (after floor/cap/affordability)
        bounds_applied : str ('floor' | 'affordability_cap' | 'cap' | 'none')
        ticket_price : float
        premium_pct_of_ticket : float
        payout_scenarios : dict
        freq_source : str
    """
    if weather_data_override is not None:
        weather_data = weather_data_override
    else:
        weather_data = get_trip_weather(G, origin, destination, month=month)

    trip_kwargs = dict(
        month=month, delay_stats=delay_stats,
        weather_risk_live=weather_data,
    )
    if congestion_overrides is not None:
        trip_kwargs["congestion_overrides"] = congestion_overrides
    if weather_multiplier is not None:
        trip_kwargs["weather_multiplier"] = weather_multiplier

    trip_result = compute_trip_risk(
        G, airport_risk, origin, destination,
        **trip_kwargs,
    )

    ml_pred = None
    if ml_models is not None and delay_stats is not None:
        route_stats = delay_stats["route_stats"]
        route_match = route_stats[
            ((route_stats["origin"] == origin) & (route_stats["dest"] == destination))
            | ((route_stats["origin"] == destination) & (route_stats["dest"] == origin))
        ]
        distance = route_match["avg_distance"].mean() if len(route_match) > 0 else 1000.0

        ml_pred = predict_disruption(
            ml_models, origin, destination, month, distance,
            delay_stats, metrics_df,
            weather_risk=trip_result["weather_risk"],
            congestion_risk=trip_result["route_congestion_risk"],
        )

    live_price_data = fetch_live_ticket_price(origin, destination, month)
    ticket_price_override = live_price_data["price"] if live_price_data else None
    ticket_source = live_price_data["source"] if live_price_data else "distance_estimate"

    act = actuarial_premium(
        trip_result, delay_stats=delay_stats,
        weather_risk_live=weather_data, metrics_df=metrics_df,
        ml_prediction=ml_pred, ticket_price_override=ticket_price_override,
    )

    freq = act["claim_frequency"]
    sev = act["claim_severity"]
    loadings = act["loadings"]

    tech_numerator = (act["expected_loss"] + loadings["lae"]
                      + loadings["risk_load"] + loadings["cat_load"]
                      + loadings["reinsurance"])
    denom = 1.0 - act["parameters"]["expense_ratio"] - act["parameters"]["profit_margin"]
    technical_premium = round(tech_numerator / max(denom, 0.10), 2)

    if act["premium"] <= act["parameters"]["min_premium"] + 0.01:
        bounds_applied = "floor"
    else:
        bounds_applied = "none"

    if ml_pred is not None:
        p_claim_base = ml_pred["p_claim"]
    else:
        p_claim_base = freq.get("p_claim", 0.0)

    weather_boost = freq.get("weather_adj", 1.0)

    return {
        "triprisk": trip_result["trip_risk"],
        "components": {
            "airport_traffic": trip_result["airport_traffic_risk"],
            "route_congestion": trip_result["route_congestion_risk"],
            "weather": trip_result["weather_risk"],
            "historical_delay": trip_result["historical_delay_risk"],
            "mechanical": trip_result["mechanical_risk"],
        },
        "weights": trip_result["weights"],
        "weather_source": trip_result["weather_source"],
        "weather_data": weather_data,
        "season": trip_result["season"],

        "p_severe_delay": ml_pred["p_severe_delay"] if ml_pred else freq.get("p_severe_delay", 0.0),
        "p_cancel": ml_pred["p_cancel"] if ml_pred else freq.get("p_cancel", 0.0),
        "p_claim_base": round(p_claim_base, 4),
        "weather_boost": round(weather_boost, 4),
        "p_claim_final": freq["p_claim"],
        "expected_delay_min": ml_pred["expected_delay_min"] if ml_pred else 0.0,

        "expected_payout": sev["expected_payout"],
        "route_distance": sev["route_distance"],

        "expected_loss": act["expected_loss"],
        "raw_expected_loss": act["raw_expected_loss"],
        "loadings": loadings,
        "adjustments": act["adjustments"],
        "technical_premium": technical_premium,
        "final_premium": act["premium"],
        "bounds_applied": bounds_applied,

        "ticket_price": act["ticket_price"],
        "ticket_source": ticket_source,
        "ticket_season": act["claim_severity"].get("ticket_season"),
        "ticket_season_mult": act["claim_severity"].get("ticket_season_mult", 1.0),
        "live_price_data": live_price_data,
        "premium_pct_of_ticket": act["premium_pct_of_ticket"],
        "payout_scenarios": act["payout_scenarios"],
        "parameters": act["parameters"],
        "freq_source": act["freq_source"],

        "trip_result": trip_result,
        "ml_prediction": ml_pred,

        "origin": origin,
        "destination": destination,
        "month": month,
    }
