"""
pricing.py — Actuarial Gross Premium calculation for B2C travel insurance.

Implements the comprehensive insurance premium pricing formula:

  GrossPremium = (E[Loss] + LAE + RiskLoad + CatLoad + ReinsCost)
                 / (1 - ExpenseRatio - ProfitMargin)

Where:
  E[Loss] = ClaimFrequency × ClaimSeverity
  ClaimFrequency = probability of a CLAIMABLE event (>3hr delay or cancellation)
  ClaimSeverity = insurance benefit payout (meals + hotel + rebooking diff, capped)

Key distinction from naive model:
  - NOT every delay is claimable. Only delays >3 hours or cancellations trigger payouts.
  - Insurance pays FIXED BENEFITS, not the full rebooking cost.
  - Premium should be realistic: $8-55 for domestic US travel delay insurance.

Primary risk factors (base):
  - Historical delay/cancellation probability (from BTS data)
  - Airport congestion (degree centrality, traffic volume)

Secondary risk factors (multipliers):
  - Network centrality (betweenness = cascade risk, PageRank = influence)
  - Real-time weather disruption risk (from Open-Meteo API)
  - Mechanical/operational risk proxy

Weather-Hub interaction factor:
  F_weather×hub = e^(η × StormRisk × HubIndex)
"""

import math

LAE_RATIO = 0.08
RISK_LOAD_RATIO = 0.10
CAT_LOAD_RATIO = 0.05
REINSURANCE_RATIO = 0.03
EXPENSE_RATIO = 0.25
PROFIT_MARGIN = 0.10

ETA_WEATHER_HUB = 0.5

MIN_PREMIUM = 7.00

FARE_PER_MILE = 0.11
FARE_FLOOR = 60.0
FARE_CEILING = 450.0

SEASON_MULTIPLIERS = {
    "winter": 1.15,
    "summer": 1.10,
    "spring": 0.95,
    "fall":   0.90,
}

MONTH_TO_SEASON = {
    1: "winter", 2: "winter", 3: "spring", 4: "spring",
    5: "spring", 6: "summer", 7: "summer", 8: "summer",
    9: "fall", 10: "fall", 11: "fall", 12: "winter",
}

def estimate_ticket_price(route_distance, month=None, hub_centrality=0.0):
    """Estimate average one-way economy ticket price from route distance.

    Based on DOT Bureau of Transportation Statistics average fares,
    adjusted for seasonal demand and hub-route congestion surcharges.

    Parameters
    ----------
    route_distance : float
        Route distance in miles.
    month : int or None
        Travel month (1-12). Applies seasonal multiplier if provided.
    hub_centrality : float
        Max betweenness centrality of origin/destination (0-1).
        High-centrality routes get a 5-10% surcharge.

    Returns
    -------
    float — estimated one-way ticket price (USD).
    """
    if route_distance <= 500:
        fare = max(FARE_FLOOR, route_distance * 0.20)
    elif route_distance <= 1500:
        fare = 60.0 + (route_distance - 500) * FARE_PER_MILE
    else:
        fare = 170.0 + (route_distance - 1500) * 0.08

    if month is not None:
        season = MONTH_TO_SEASON.get(month, "spring")
        fare *= SEASON_MULTIPLIERS[season]

    hub_surcharge = 1.0 + 0.10 * min(hub_centrality / 0.10, 1.0)
    fare *= hub_surcharge

    return round(min(max(fare, FARE_FLOOR), FARE_CEILING), 2)

def estimate_claim_frequency(trip_risk_result, delay_stats=None,
                              weather_risk_live=None, metrics_df=None):
    """Estimate the probability of a CLAIMABLE disruption event.

    Key: Travel insurance only pays out for:
      - Delays > 3 hours (not DOT's >15 min threshold)
      - Cancellations
      - Diversions

    Historical BTS data: ~3-5% of flights are delayed >3hrs, ~2% cancelled.
    Combined claimable event rate: ~5-7% baseline.

    Parameters
    ----------
    trip_risk_result : dict
        Output from compute_trip_risk().
    delay_stats : dict, optional
        Historical delay statistics (airport_stats, route_stats).
    weather_risk_live : dict, optional
        Output from get_trip_weather() with live weather risk.
    metrics_df : pd.DataFrame, optional
        Network centrality metrics.

    Returns
    -------
    dict with claim frequency components.
    """
    origin = trip_risk_result["origin"]
    destination = trip_risk_result["destination"]

    base_severe_delay_rate = 0.04
    base_cancel_rate = 0.02

    if delay_stats is not None:
        airport_stats = delay_stats["airport_stats"]
        route_stats = delay_stats["route_stats"]

        origin_delay = airport_stats.loc[origin, "pct_delayed"] if origin in airport_stats.index else 0.20
        dest_delay = airport_stats.loc[destination, "pct_delayed"] if destination in airport_stats.index else 0.20
        origin_cancel = airport_stats.loc[origin, "cancel_rate"] if origin in airport_stats.index else base_cancel_rate
        dest_cancel = airport_stats.loc[destination, "cancel_rate"] if destination in airport_stats.index else base_cancel_rate

        route_match = route_stats[
            ((route_stats["origin"] == origin) & (route_stats["dest"] == destination))
            | ((route_stats["origin"] == destination) & (route_stats["dest"] == origin))
        ]
        if len(route_match) > 0:
            pct_delayed_15m = route_match["pct_delayed"].mean()
            base_cancel_rate = route_match["cancel_rate"].mean()
        else:
            pct_delayed_15m = 0.5 * origin_delay + 0.5 * dest_delay
            base_cancel_rate = 0.5 * origin_cancel + 0.5 * dest_cancel

        base_severe_delay_rate = pct_delayed_15m * 0.20

    weather_adj = 1.0
    storm_risk = 0.0
    if weather_risk_live is not None and weather_risk_live.get("live", False):
        live_risk = weather_risk_live["combined_risk"]
        storm_risk = live_risk
        if live_risk > 0.3:
            weather_adj = 1.0 + 2.0 * (live_risk - 0.3)
        elif live_risk > 0.1:
            weather_adj = 1.0 + 0.5 * (live_risk - 0.1)
    else:
        heuristic_weather = trip_risk_result.get("weather_risk", 0.5)
        storm_risk = heuristic_weather
        weather_adj = 1.0 + 0.8 * (heuristic_weather - 0.3) if heuristic_weather > 0.3 else 1.0

    congestion_risk = trip_risk_result.get("route_congestion_risk", 0.5)
    congestion_adj = 1.0 + 0.3 * congestion_risk

    hub_index = trip_risk_result.get("airport_traffic_risk", 0.5)
    if metrics_df is not None:
        origin_btwn = metrics_df.loc[origin, "betweenness_centrality"] if origin in metrics_df.index else 0.5
        dest_btwn = metrics_df.loc[destination, "betweenness_centrality"] if destination in metrics_df.index else 0.5
        hub_index = max(origin_btwn, dest_btwn)

    weather_hub_factor = math.exp(ETA_WEATHER_HUB * storm_risk * hub_index)

    p_severe_delay = min(base_severe_delay_rate * weather_adj * congestion_adj, 0.40)
    p_cancel = min(base_cancel_rate * weather_adj * weather_hub_factor, 0.20)

    p_claim = min(p_severe_delay + p_cancel * (1 - p_severe_delay), 0.50)

    return {
        "p_claim": round(p_claim, 4),
        "p_severe_delay": round(p_severe_delay, 4),
        "p_cancel": round(p_cancel, 4),
        "base_severe_delay_rate": round(base_severe_delay_rate, 4),
        "base_cancel_rate": round(base_cancel_rate, 4),
        "weather_adj": round(weather_adj, 4),
        "congestion_adj": round(congestion_adj, 4),
        "weather_hub_interaction": round(weather_hub_factor, 4),
        "hub_index": round(hub_index, 4),
        "storm_risk": round(storm_risk, 4),
    }

BENEFIT_MEAL_DELAY = 50.0
BENEFIT_HOTEL_OVERNIGHT = 150.0
BENEFIT_REBOOK_CAP = 300.0

PROB_OVERNIGHT_GIVEN_CLAIM = 0.25
PROB_REBOOK_GIVEN_CLAIM = 0.40

def estimate_claim_severity(origin, destination, delay_stats=None,
                             route_congestion=0.5, ticket_price_override=None,
                             month=None, hub_centrality=0.0):
    """Estimate the average insurance payout per claimable event.

    NOT the full rebooking cost — insurance pays FIXED BENEFITS:
      - Meals + incidentals for delays
      - Hotel if overnight
      - Rebooking cost difference (capped)

    Parameters
    ----------
    origin, destination : str
        IATA codes.
    delay_stats : dict, optional
        Historical delay statistics.
    route_congestion : float
        Route congestion risk (0-1).
    month : int or None
        Travel month (1-12) for seasonal ticket pricing.
    hub_centrality : float
        Max betweenness centrality of the route endpoints.

    Returns
    -------
    dict with expected payout breakdown.
    """
    route_distance = 1000.0
    if delay_stats is not None:
        route_stats = delay_stats["route_stats"]
        route_match = route_stats[
            ((route_stats["origin"] == origin) & (route_stats["dest"] == destination))
            | ((route_stats["origin"] == destination) & (route_stats["dest"] == origin))
        ]
        if len(route_match) > 0:
            route_distance = route_match["avg_distance"].mean()

    if ticket_price_override is not None:
        ticket_price = ticket_price_override
    else:
        ticket_price = estimate_ticket_price(route_distance, month=month,
                                             hub_centrality=hub_centrality)

    overnight_prob = PROB_OVERNIGHT_GIVEN_CLAIM
    if delay_stats is not None and origin in delay_stats["airport_stats"].index:
        avg_delay = delay_stats["airport_stats"].loc[origin, "avg_dep_delay"]
        if avg_delay > 30:
            overnight_prob = 0.35
        if avg_delay > 60:
            overnight_prob = 0.45

    rebook_diff_pct = 0.25 + 0.35 * route_congestion

    rebook_diff = min(ticket_price * rebook_diff_pct, BENEFIT_REBOOK_CAP)

    expected_payout = BENEFIT_MEAL_DELAY
    expected_payout += overnight_prob * BENEFIT_HOTEL_OVERNIGHT
    expected_payout += PROB_REBOOK_GIVEN_CLAIM * rebook_diff

    ticket_season = MONTH_TO_SEASON.get(month, "spring") if month else None
    ticket_season_mult = SEASON_MULTIPLIERS.get(ticket_season, 1.0) if ticket_season else 1.0

    return {
        "expected_payout": round(expected_payout, 2),
        "meal_benefit": BENEFIT_MEAL_DELAY,
        "hotel_benefit": round(overnight_prob * BENEFIT_HOTEL_OVERNIGHT, 2),
        "rebook_benefit": round(PROB_REBOOK_GIVEN_CLAIM * rebook_diff, 2),
        "overnight_probability": round(overnight_prob, 2),
        "rebook_diff_estimate": round(rebook_diff, 2),
        "route_distance": round(route_distance, 1),
        "ticket_price": ticket_price,
        "ticket_season": ticket_season,
        "ticket_season_mult": ticket_season_mult,
    }

def estimate_payout_scenarios(claim_severity):
    """Estimate what travelers receive under different disruption scenarios.

    Parameters
    ----------
    claim_severity : dict
        Output from estimate_claim_severity().

    Returns
    -------
    dict with scenario payouts.
    """
    ticket = claim_severity["ticket_price"]
    rebook_diff = claim_severity["rebook_diff_estimate"]

    return {
        "delay_3hr": {
            "scenario": "Flight delayed 3-6 hours",
            "payout": BENEFIT_MEAL_DELAY,
            "covers": "Meals + incidentals",
        },
        "delay_overnight": {
            "scenario": "Flight delayed overnight",
            "payout": round(BENEFIT_MEAL_DELAY + BENEFIT_HOTEL_OVERNIGHT, 2),
            "covers": "Meals + hotel stay",
        },
        "cancellation": {
            "scenario": "Flight cancelled, rebooked",
            "payout": round(BENEFIT_MEAL_DELAY + min(rebook_diff, BENEFIT_REBOOK_CAP), 2),
            "covers": "Meals + rebooking cost difference",
        },
        "cancel_overnight": {
            "scenario": "Cancelled, next-day rebooking",
            "payout": round(BENEFIT_MEAL_DELAY + BENEFIT_HOTEL_OVERNIGHT + min(rebook_diff, BENEFIT_REBOOK_CAP), 2),
            "covers": "Meals + hotel + rebooking difference",
        },
        "ticket_price": ticket,
    }

def actuarial_premium(trip_risk_result, delay_stats=None,
                       weather_risk_live=None, metrics_df=None,
                       ml_prediction=None, ticket_price_override=None,
                       lae_ratio=LAE_RATIO, risk_load_ratio=RISK_LOAD_RATIO,
                       cat_load_ratio=CAT_LOAD_RATIO, reins_ratio=REINSURANCE_RATIO,
                       expense_ratio=EXPENSE_RATIO, profit_margin=PROFIT_MARGIN):
    """Compute the actuarial gross premium for a trip insurance policy.

    GrossPremium = (E[Loss] + LAE + RiskLoad + CatLoad + ReinsCost)
                   / (1 - ExpenseRatio - ProfitMargin)

    Returns realistic travel delay insurance premiums ($8-75 range).

    Parameters
    ----------
    trip_risk_result : dict
        Output from compute_trip_risk().
    delay_stats : dict, optional
        Historical delay statistics.
    weather_risk_live : dict, optional
        Weather data from get_trip_weather().
    metrics_df : pd.DataFrame, optional
        Network centrality metrics.
    ml_prediction : dict, optional
        Output from ml_model.predict_disruption(). If provided, overrides
        formula-based claim frequency with ML-predicted probabilities.

    Returns
    -------
    dict with full premium breakdown including ticket price context.
    """
    origin = trip_risk_result["origin"]
    destination = trip_risk_result["destination"]

    if ml_prediction is not None:
        freq = {
            "p_claim": ml_prediction["p_claim"],
            "p_severe_delay": ml_prediction["p_severe_delay"],
            "p_cancel": ml_prediction["p_cancel"],
            "base_severe_delay_rate": ml_prediction["p_severe_delay"],
            "base_cancel_rate": ml_prediction["p_cancel"],
            "weather_adj": 1.0,
            "congestion_adj": 1.0,
            "weather_hub_interaction": 1.0,
            "hub_index": 0.0,
            "storm_risk": 0.0,
            "source": "ml_model",
        }
        if weather_risk_live is not None and weather_risk_live.get("live", False):
            freq["storm_risk"] = weather_risk_live["combined_risk"]
    else:
        freq = estimate_claim_frequency(
            trip_risk_result, delay_stats=delay_stats,
            weather_risk_live=weather_risk_live, metrics_df=metrics_df,
        )

    route_congestion = trip_risk_result.get("route_congestion_risk", 0.5)

    hub_cent = 0.0
    if metrics_df is not None:
        origin_btwn_s = metrics_df.loc[origin, "betweenness_centrality"] if origin in metrics_df.index else 0.0
        dest_btwn_s = metrics_df.loc[destination, "betweenness_centrality"] if destination in metrics_df.index else 0.0
        hub_cent = max(origin_btwn_s, dest_btwn_s)

    trip_month = trip_risk_result.get("month")

    severity = estimate_claim_severity(
        origin, destination,
        delay_stats=delay_stats,
        route_congestion=route_congestion,
        ticket_price_override=ticket_price_override,
        month=trip_month,
        hub_centrality=hub_cent,
    )

    expected_loss = freq["p_claim"] * severity["expected_payout"]

    centrality_mult = 1.0
    if metrics_df is not None:
        origin_btwn = metrics_df.loc[origin, "betweenness_centrality"] if origin in metrics_df.index else 0.0
        dest_btwn = metrics_df.loc[destination, "betweenness_centrality"] if destination in metrics_df.index else 0.0
        origin_deg = metrics_df.loc[origin, "degree_centrality"] if origin in metrics_df.index else 0.0
        dest_deg = metrics_df.loc[destination, "degree_centrality"] if destination in metrics_df.index else 0.0

        avg_btwn = 0.5 * (origin_btwn + dest_btwn)
        avg_deg = 0.5 * (origin_deg + dest_deg)
        centrality_mult = 1.0 + 0.15 * avg_btwn + 0.10 * avg_deg

    mech_mult = 1.0
    if delay_stats is not None:
        airport_stats = delay_stats["airport_stats"]
        origin_carrier = airport_stats.loc[origin, "avg_carrier_delay"] if origin in airport_stats.index else 5.0
        dest_carrier = airport_stats.loc[destination, "avg_carrier_delay"] if destination in airport_stats.index else 5.0
        avg_carrier_delay = 0.5 * (origin_carrier + dest_carrier)
        mech_mult = 1.0 + 0.02 * max(avg_carrier_delay - 5.0, 0)
        mech_mult = min(mech_mult, 1.30)

    adjusted_loss = expected_loss * centrality_mult * mech_mult

    lae = adjusted_loss * lae_ratio
    risk_load = adjusted_loss * risk_load_ratio

    storm_risk = freq.get("storm_risk", 0.0)
    cat_multiplier = 1.0 + 2.0 * storm_risk
    cat_load = adjusted_loss * cat_load_ratio * cat_multiplier

    reins_cost = adjusted_loss * reins_ratio

    numerator = adjusted_loss + lae + risk_load + cat_load + reins_cost
    denominator = max(1 - expense_ratio - profit_margin, 0.10)
    gross_premium = numerator / denominator

    gross_premium = max(gross_premium, MIN_PREMIUM)
    capped_by = None

    payout_scenarios = estimate_payout_scenarios(severity)

    ticket_price = severity["ticket_price"]
    premium_pct_of_ticket = round(gross_premium / ticket_price * 100, 1) if ticket_price > 0 else 0.0

    return {
        "premium": round(gross_premium, 2),
        "ticket_price": ticket_price,
        "premium_pct_of_ticket": premium_pct_of_ticket,
        "expected_loss": round(adjusted_loss, 2),
        "raw_expected_loss": round(expected_loss, 2),
        "claim_frequency": freq,
        "claim_severity": severity,
        "payout_scenarios": payout_scenarios,
        "loadings": {
            "lae": round(lae, 2),
            "risk_load": round(risk_load, 2),
            "cat_load": round(cat_load, 2),
            "reinsurance": round(reins_cost, 2),
        },
        "adjustments": {
            "centrality_multiplier": round(centrality_mult, 4),
            "mechanical_multiplier": round(mech_mult, 4),
            "cat_weather_multiplier": round(cat_multiplier, 4),
        },
        "capped_by": capped_by,
        "parameters": {
            "expense_ratio": expense_ratio,
            "profit_margin": profit_margin,
            "lae_ratio": lae_ratio,
            "risk_load_ratio": risk_load_ratio,
            "cat_load_ratio": cat_load_ratio,
            "reins_ratio": reins_ratio,
            "min_premium": MIN_PREMIUM,
        },
        "origin": origin,
        "destination": destination,
        "season": trip_risk_result.get("season", "unknown"),
        "freq_source": "ml_model" if ml_prediction is not None else "formula",
    }

def premium_quote(trip_risk_result, base_price=50.0, alpha=2.0):
    """Simple risk-adjusted premium: Premium = base × (1 + α × TripRisk)."""
    trip_risk = trip_risk_result["trip_risk"]
    premium = base_price * (1 + alpha * trip_risk)
    return {
        "premium": round(premium, 2),
        "base_price": base_price,
        "alpha": alpha,
        "trip_risk": trip_risk,
        "origin": trip_risk_result["origin"],
        "destination": trip_risk_result["destination"],
        "season": trip_risk_result["season"],
    }

def expected_loss_premium(trip_risk_result, avg_payout=500.0, margin=0.30):
    """Expected-loss premium: P(disruption) × AvgPayout × (1 + margin)."""
    p_disruption = trip_risk_result["trip_risk"] * 0.40
    expected_loss = p_disruption * avg_payout
    premium = expected_loss * (1 + margin)
    return {
        "premium": round(premium, 2),
        "expected_loss": round(expected_loss, 2),
        "p_disruption": round(p_disruption, 4),
        "avg_payout": avg_payout,
        "margin": margin,
    }
