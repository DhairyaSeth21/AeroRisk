"""
main.py — Demo runner for AeroRisk B2C Travel Insurance Pricing Engine.

Full pipeline:
1. Load flight data (7M rows of 2024 BTS data)
2. Build aviation network graph + compute centrality metrics
3. Train ML model on flight data (GradientBoosting for disruption prediction)
4. Fetch historical monthly weather from Open-Meteo (origin + dest + en-route)
5. Quote sample trips (ML-predicted frequency + actuarial premium)
6. Run scenario simulations
7. Print leaderboards
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from src.load_data import load_all
from src.build_graph import build_aviation_graph, get_graph_summary
from src.metrics import compute_all_metrics
from src.risk_model import (
    compute_airport_risk, compute_route_risk, compute_airline_exposure,
    compute_trip_risk,
)
from src.pricing import (
    premium_quote, actuarial_premium,
    estimate_payout_scenarios,
)
from src.simulator import (
    simulate_congestion_spike, simulate_weather_shift,
)
from src.weather_api import get_trip_weather, HIST_YEAR
from src.ml_model import (
    build_training_features, train_models, save_models, load_models,
    predict_disruption,
)

def _print_header(title):
    print(f"\n{'=' * 70}")
    print(f"  {title}")
    print(f"{'=' * 70}")

def _print_section(title):
    print(f"\n--- {title} ---")

def main():
    _print_header("AeroRisk — Network-Aware B2C Travel Insurance Pricing Engine")
    print("  Pipeline:")
    print("    1. Historical BTS 2024 data  -> airport/route delay + cancellation rates")
    print("    2. NetworkX centrality        -> systemic congestion/cascade multipliers")
    print("    3. Open-Meteo weather archive -> seasonal risk overlay (origin + dest + en-route)")
    print("    4. GBM ML models              -> predict P(>3hr delay), P(cancel) for any pair")
    print("    5. Actuarial pricing           -> Technical Premium -> Final Premium (bounded)")

    _print_section("Step 1: Loading flight data")
    data_dir = os.path.join(os.path.dirname(__file__), "data", "raw")
    data = load_all(data_dir)
    airports_df = data["airports"]
    routes_df = data["routes"]
    delay_stats = data["delay_stats"]
    flights_df = data["flights_df"]

    if data["synthetic"]:
        print("  (Using synthetic data — place flight_data_2024.csv in data/raw/)")
    else:
        print(f"  Airports: {len(airports_df)}")
        print(f"  Route-carrier pairs: {len(routes_df)}")
        if delay_stats:
            print(f"  Airport delay profiles: {len(delay_stats['airport_stats'])}")
            print(f"  Route delay profiles: {len(delay_stats['route_stats'])}")

    _print_section("Step 2: Building aviation network graph")
    G = build_aviation_graph(airports_df, routes_df)
    summary = get_graph_summary(G)
    print(f"  Nodes (airports): {summary['num_nodes']}")
    print(f"  Edges (routes):   {summary['num_edges']}")
    print(f"  Density: {summary['density']:.6f}")
    print(f"  Busiest hub: {summary['max_degree_airport']} ({summary['max_degree']} connections)")

    _print_section("Step 3: Computing network centrality metrics")
    metrics_df = compute_all_metrics(G)

    _print_section("Step 4: Computing risk scores")
    airport_risk = compute_airport_risk(metrics_df)
    route_risk_df = compute_route_risk(G, airport_risk)

    _print_section("Step 5: ML Disruption Prediction Model")

    ml_models = load_models()
    if ml_models is None and flights_df is not None and delay_stats is not None:
        print("  No cached model found — training from flight data...")
        X, y_severe, y_cancel, y_delay = build_training_features(
            flights_df, delay_stats, metrics_df,
        )
        ml_models = train_models(X, y_severe, y_cancel, y_delay)
        save_models(ml_models)
    elif ml_models is not None:
        m = ml_models["metrics"]
        print(f"  Loaded cached ML models")
        print(f"    Severe delay:  ROC-AUC={m['severe_roc_auc']}  PR-AUC={m['severe_pr_auc']}  Brier={m['severe_brier']}  (baseline acc={m['severe_baseline_acc']})")
        print(f"    Cancellation:  ROC-AUC={m['cancel_roc_auc']}  PR-AUC={m['cancel_pr_auc']}  Brier={m['cancel_brier']}  (baseline acc={m['cancel_baseline_acc']})")
        print(f"    Delay regressor R²: {m['delay_r2']}")
    else:
        print("  No flight data available for ML training — using formula-based pricing")

    del flights_df
    data["flights_df"] = None

    _print_section("Step 6: Trip Quotes (ML + Historical Weather + Actuarial)")

    sample_trips = [
        ("JFK", "LAX", 1),
        ("ORD", "ATL", 7),
        ("DEN", "SFO", 12),
        ("MIA", "BOS", 3),
    ]

    valid_trips = [(o, d, m) for o, d, m in sample_trips
                   if o in G.nodes and d in G.nodes]

    if not valid_trips:
        top_risk_airports = airport_risk.sort_values(ascending=False)
        if len(top_risk_airports) >= 3:
            valid_trips = [(top_risk_airports.index[0], top_risk_airports.index[2], 1)]

    first_actuarial = None
    first_trip_result = None
    first_weather_data = None

    for origin, destination, month in valid_trips:
        print(f"\n  {origin} -> {destination} (month={month})")
        weather_data = get_trip_weather(G, origin, destination, month=month)

        trip_result = compute_trip_risk(
            G, airport_risk, origin, destination,
            month=month, delay_stats=delay_stats,
            weather_risk_live=weather_data,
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
            )

        act_quote = actuarial_premium(
            trip_result, delay_stats=delay_stats,
            weather_risk_live=weather_data, metrics_df=metrics_df,
            ml_prediction=ml_pred,
        )

        if first_actuarial is None:
            first_actuarial = act_quote
            first_trip_result = trip_result
            first_weather_data = weather_data

        season = trip_result["season"]
        wx_src = trip_result["weather_source"]
        print(f"\n  {origin} -> {destination} ({season.title()}, month={month})")
        print(f"  {'─' * 65}")

        if weather_data.get("live"):
            o_wx = weather_data["origin_weather"]["risk"]
            d_wx = weather_data["destination_weather"]["risk"]
            print(f"  Weather [{wx_src}, {HIST_YEAR} month-{month}]:")
            print(f"    {origin}: {o_wx.get('conditions', 'N/A')}  (risk={o_wx['risk_score']:.3f})")
            print(f"    {destination}: {d_wx.get('conditions', 'N/A')}  (risk={d_wx['risk_score']:.3f})")
            enroute = weather_data.get("enroute_weather", [])
            if enroute:
                max_er = max(r["risk"]["risk_score"] for r in enroute)
                print(f"    En-route ({len(enroute)} waypoints): max risk={max_er:.3f}")
            print(f"    Combined (40% endpoints + 60% en-route): {weather_data['combined_risk']:.3f}")

        print(f"  TripRisk Score:          {trip_result['trip_risk']:.4f}")
        print(f"    Airport Traffic:       {trip_result['airport_traffic_risk']:.4f}  (w={trip_result['weights']['airport_traffic']})")
        print(f"    Route Congestion:      {trip_result['route_congestion_risk']:.4f}  (w={trip_result['weights']['route_congestion']})")
        print(f"    Weather ({wx_src}):  {trip_result['weather_risk']:.4f}  (w={trip_result['weights']['weather']})")
        print(f"    Historical Delay:      {trip_result['historical_delay_risk']:.4f}  (w={trip_result['weights']['historical_delay']})")
        print(f"    Mechanical/Ops:        {trip_result['mechanical_risk']:.4f}  (w={trip_result['weights']['mechanical']})")

        freq = act_quote["claim_frequency"]
        sev = act_quote["claim_severity"]
        freq_src = act_quote.get("freq_source", "formula")
        if ml_pred:
            print(f"  ML Prediction [{freq_src}]:")
            print(f"    P(>3hr delay):         {ml_pred['p_severe_delay']:.2%}")
            print(f"    P(cancellation):       {ml_pred['p_cancel']:.2%}")
            print(f"    Expected delay:        {ml_pred['expected_delay_min']:.0f} min")

        ticket = act_quote["ticket_price"]
        pct = act_quote["premium_pct_of_ticket"]
        capped = act_quote.get("affordability_capped", False)

        raw_loss = act_quote["raw_expected_loss"]
        loadings = act_quote["loadings"]
        tech_numerator = act_quote["expected_loss"] + loadings["lae"] + loadings["risk_load"] + loadings["cat_load"] + loadings["reinsurance"]
        tech_premium = tech_numerator / 0.65

        print(f"  Ticket Price (est):      ${ticket:.2f}  ({sev['route_distance']:.0f} mi)")
        print(f"  Technical Premium:       ${tech_premium:.2f}  (actuarial, before bounds)")
        cap_reason = "affordability cap" if capped else ("floor" if act_quote['premium'] <= 8.01 else "within bounds")
        print(f"  Final Premium:           ${act_quote['premium']:.2f}  ({pct}% of ticket)  [{cap_reason}]")
        print(f"    P(claimable event):    {freq['p_claim']:.2%}")
        print(f"    E[payout per claim]:   ${sev['expected_payout']:.2f}")
        print(f"    E[loss] per policy:    ${act_quote['expected_loss']:.2f}")
        print(f"    Centrality mult:       {act_quote['adjustments']['centrality_multiplier']:.3f}")
        print(f"    Mechanical mult:       {act_quote['adjustments']['mechanical_multiplier']:.3f}")
        print(f"    Loadings: LAE=${loadings['lae']:.2f} Risk=${loadings['risk_load']:.2f} Cat=${loadings['cat_load']:.2f} Reins=${loadings['reinsurance']:.2f}")

        payouts = act_quote["payout_scenarios"]
        print(f"  If disrupted, you receive:")
        print(f"    3-6hr delay:           ${payouts['delay_3hr']['payout']:.2f}  ({payouts['delay_3hr']['covers']})")
        print(f"    Overnight delay:       ${payouts['delay_overnight']['payout']:.2f}  ({payouts['delay_overnight']['covers']})")
        print(f"    Cancellation:          ${payouts['cancellation']['payout']:.2f}  ({payouts['cancellation']['covers']})")
        print(f"    Cancel + overnight:    ${payouts['cancel_overnight']['payout']:.2f}  ({payouts['cancel_overnight']['covers']})")

    origin, destination, month = valid_trips[0]
    scenario_weather = first_weather_data

    _print_section("Step 7: Scenario — Congestion Spike at " + origin)
    print(f"\n  Baseline check: Quote TripRisk = {first_trip_result['trip_risk']:.4f}")

    congestion_result = simulate_congestion_spike(
        G, airport_risk, origin, destination,
        congested_airport=origin, multiplier=2.0,
        month=month, delay_stats=delay_stats,
        weather_risk_live=scenario_weather,
        base_price=50.0, alpha=2.0,
    )

    before = congestion_result["before"]
    after = congestion_result["after"]
    delta = congestion_result["delta"]

    print(f"  Scenario baseline TripRisk  = {before['trip_risk']:.4f}  ({'MATCH' if abs(before['trip_risk'] - first_trip_result['trip_risk']) < 1e-4 else 'MISMATCH'})")

    print(f"\n  Trip: {origin} -> {destination}")
    print(f"  {'Metric':<25} {'Before':>10} {'After':>10} {'Delta':>10}")
    print(f"  {'─' * 55}")
    print(f"  {'TripRisk':<25} {before['trip_risk']:>10.4f} {after['trip_risk']:>10.4f} {delta['trip_risk_delta']:>+10.4f}")
    print(f"  {'Premium ($)':<25} {before['premium']:>10.2f} {after['premium']:>10.2f} {delta['premium_delta']:>+10.2f}")
    print(f"  {'Premium Change':<25} {'':>10} {'':>10} {delta['premium_pct_change']:>+9.1f}%")
    print(f"\n  Component breakdown:")
    print(f"    Airport Traffic:   {before['breakdown']['airport_traffic']:.4f} -> {after['breakdown']['airport_traffic']:.4f}")
    print(f"    Route Congestion:  {before['breakdown']['route_congestion']:.4f} -> {after['breakdown']['route_congestion']:.4f}")
    print(f"    Weather:           {before['breakdown']['weather']:.4f} -> {after['breakdown']['weather']:.4f}  (unchanged — congestion-only scenario)")
    print(f"    Historical Delay:  {before['breakdown']['historical_delay']:.4f} -> {after['breakdown']['historical_delay']:.4f}")
    print(f"    Mechanical/Ops:    {before['breakdown']['mechanical']:.4f} -> {after['breakdown']['mechanical']:.4f}")

    _print_section("Step 8: Scenario — Weather Worsening (1.8x)")

    weather_result = simulate_weather_shift(
        G, airport_risk, origin, destination,
        weather_multiplier=1.8, month=month,
        delay_stats=delay_stats,
        weather_risk_live=scenario_weather,
        base_price=50.0, alpha=2.0,
    )

    bw = weather_result["before"]
    aw = weather_result["after"]
    dw = weather_result["delta"]

    print(f"\n  Trip: {origin} -> {destination}")
    print(f"  {'Metric':<25} {'Before':>10} {'After':>10} {'Delta':>10}")
    print(f"  {'─' * 55}")
    print(f"  {'TripRisk':<25} {bw['trip_risk']:>10.4f} {aw['trip_risk']:>10.4f} {dw['trip_risk_delta']:>+10.4f}")
    print(f"  {'Premium ($)':<25} {bw['premium']:>10.2f} {aw['premium']:>10.2f} {dw['premium_delta']:>+10.2f}")
    print(f"  {'Premium Change':<25} {'':>10} {'':>10} {dw['premium_pct_change']:>+9.1f}%")
    print(f"\n  Component breakdown:")
    print(f"    Weather:           {bw['breakdown']['weather']:.4f} -> {aw['breakdown']['weather']:.4f}  (1.8x multiplier applied)")

    _print_section("Step 9: Actuarial Model Parameters")
    if first_actuarial:
        p = first_actuarial["parameters"]
        print(f"  Gross Premium = (E[Loss] + LAE + RiskLoad + CatLoad + Reins) / (1 - Expenses - Margin)")
        print(f"  E[Loss] = P(claimable event) x E[payout per claim]")
        print(f"  Claimable = delay >3hrs OR cancellation (NOT DOT >15min threshold)")
        print(f"")
        print(f"  {'Parameter':<35} {'Value':>10}")
        print(f"  {'─' * 48}")
        print(f"  {'LAE ratio (Loss Adj. Expense)':<35} {p['lae_ratio']:>9.0%}")
        print(f"  {'Risk load (parameter uncertainty)':<35} {p['risk_load_ratio']:>9.0%}")
        print(f"  {'Catastrophe load (base)':<35} {p['cat_load_ratio']:>9.0%}")
        print(f"  {'Reinsurance cost':<35} {p['reins_ratio']:>9.0%}")
        print(f"  {'Expense ratio (admin/distrib.)':<35} {p['expense_ratio']:>9.0%}")
        print(f"  {'Target profit margin':<35} {p['profit_margin']:>9.0%}")
        print(f"  {'Premium floor':<35} {'$' + str(p['min_premium']):>9}")
        print(f"  {'Premium cap':<35} {'$' + str(p['max_premium']):>9}")
        print(f"  {'Affordability cap (% of ticket)':<35} {p['max_premium_pct_of_ticket']:>9.0%}")
        print(f"")
        print(f"  Denominator = 1 - {p['expense_ratio']:.0%} - {p['profit_margin']:.0%} = {1 - p['expense_ratio'] - p['profit_margin']:.0%}")
        print(f"  Premiums bounded by: max(${{floor}}, min(${{cap}}, {p['max_premium_pct_of_ticket']:.0%} x ticket))")

    _print_section("Step 10: Top Risky Hubs & Routes")

    top_airports = airport_risk.sort_values(ascending=False).head(15)
    print(f"\n  Top 15 Riskiest Airport Hubs (Network Risk):")
    print(f"  {'Rank':<5} {'Code':<6} {'NetRisk':>8} {'DelayScore':>11} {'AvgDelay':>9} {'Cancel%':>8}")
    print(f"  {'─' * 55}")
    for i, (code, risk) in enumerate(top_airports.items(), 1):
        if delay_stats and code in delay_stats["airport_stats"].index:
            row = delay_stats["airport_stats"].loc[code]
            dscore = row.get("delay_score", 0)
            avg_delay = row.get("avg_dep_delay", 0)
            cancel = row.get("cancel_rate", 0) * 100
        else:
            dscore, avg_delay, cancel = 0, 0, 0
        print(f"  {i:<5} {code:<6} {risk:>8.4f} {dscore:>11.4f} {avg_delay:>8.1f}m {cancel:>7.2f}%")

    if delay_stats:
        print(f"\n  Top 15 Most Delay-Prone Airports (Historical Data):")
        top_delay = delay_stats["airport_stats"].sort_values("delay_score", ascending=False).head(15)
        print(f"  {'Rank':<5} {'Code':<6} {'DelayScore':>11} {'AvgDelay':>9} {'WeatherDly':>11} {'NAS_Dly':>8} {'Cancel%':>8}")
        print(f"  {'─' * 65}")
        for i, (code, row) in enumerate(top_delay.iterrows(), 1):
            print(f"  {i:<5} {code:<6} {row['delay_score']:>11.4f} "
                  f"{row['avg_dep_delay']:>8.1f}m {row['avg_weather_delay']:>10.1f}m "
                  f"{row['avg_nas_delay']:>7.1f}m {row['cancel_rate']*100:>7.2f}%")

    top_routes = route_risk_df.sort_values("route_risk", ascending=False).head(10)
    print(f"\n  Top 10 Riskiest Routes (Network):")
    print(f"  {'Rank':<5} {'Route':<12} {'Risk':>8} {'Airlines':>9}")
    print(f"  {'─' * 40}")
    for i, (_, row) in enumerate(top_routes.iterrows(), 1):
        print(f"  {i:<5} {row['src']}-{row['dst']:<7} {row['route_risk']:>8.4f} {len(row['airlines']):>9}")

    _print_header("AeroRisk Demo Complete")
    print(f"  Data source: {'Real BTS 2024 flight data' if not data['synthetic'] else 'Synthetic'}")
    print(f"  Graph: {summary['num_nodes']} airports, {summary['num_edges']} routes")
    print(f"  Risk model: 5-component TripRisk + GBM ML disruption prediction")
    print(f"  Pricing: Actuarial Gross Premium = (E[Loss] + LAE + RiskLoad + CatLoad + Reins) / (1 - Expenses - Margin)")
    print(f"  Weather: Historical monthly via Open-Meteo Archive API (origin + dest + en-route)")
    if ml_models:
        m = ml_models["metrics"]
        print(f"  ML model: severe ROC-AUC={m['severe_roc_auc']}, cancel ROC-AUC={m['cancel_roc_auc']}, delay R²={m['delay_r2']}")
    if valid_trips and first_actuarial:
        o, d, mo = valid_trips[0]
        print(f"  Sample: {o}->{d} month={mo} | TripRisk={first_trip_result['trip_risk']:.4f} | Ticket~${first_actuarial['ticket_price']:.0f} | Premium=${first_actuarial['premium']:.2f} ({first_actuarial['premium_pct_of_ticket']}% of ticket)")
    print(f"{'=' * 70}\n")

if __name__ == "__main__":
    main()
