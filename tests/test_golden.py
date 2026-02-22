"""
test_golden.py — Golden test for JFK→LAX month=1.

Verifies that the full pipeline (data → graph → metrics → ML → weather → pricing)
produces consistent, reproducible results. If any formula changes, this test
fails and you know you broke something.

When real flight data (flight_data_2024.csv) is available, frozen golden values
are checked. With synthetic data, only structural/sanity checks run.

Run: python -m pytest tests/test_golden.py -v
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.load_data import load_all
from src.build_graph import build_aviation_graph
from src.metrics import compute_all_metrics
from src.risk_model import compute_airport_risk
from src.ml_model import load_models
from src.quote import explain_trip_quote

def _load_pipeline():
    """Load the full pipeline (cached ML model required)."""
    data_dir = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
    data = load_all(data_dir)
    G = build_aviation_graph(data["airports"], data["routes"])
    metrics_df = compute_all_metrics(G)
    airport_risk = compute_airport_risk(metrics_df)
    ml_models = load_models()
    is_synthetic = data.get("synthetic", False)
    return G, airport_risk, data["delay_stats"], metrics_df, ml_models, is_synthetic

def test_jfk_lax_january():
    """Golden test: JFK→LAX January quote must be reproducible."""
    G, airport_risk, delay_stats, metrics_df, ml_models, is_synthetic = _load_pipeline()
    assert ml_models is not None, "Cached ML model required — run main.py first"

    q = explain_trip_quote(
        G, airport_risk, "JFK", "LAX", month=1,
        delay_stats=delay_stats, metrics_df=metrics_df, ml_models=ml_models,
    )

    assert 0 < q["triprisk"] < 1, f"TripRisk out of range: {q['triprisk']}"
    for comp in ["airport_traffic", "route_congestion", "weather",
                 "historical_delay", "mechanical"]:
        assert comp in q["components"], f"Missing component: {comp}"
        assert 0 <= q["components"][comp] <= 1, f"{comp} out of [0,1]: {q['components'][comp]}"

    assert q["technical_premium"] > 0, "Technical premium must be positive"
    assert q["final_premium"] >= q["parameters"]["min_premium"], "Below floor"
    assert q["ticket_price"] > 0, "Ticket price must be positive"
    assert q["premium_pct_of_ticket"] < 100, "Premium > ticket price"

    assert 0 < q["p_claim_final"] < 1, f"p_claim_final out of range: {q['p_claim_final']}"
    assert q["weather_boost"] >= 1.0, "Weather boost should be >= 1"

    assert q["weather_source"] == "historical_api"

    assert q["bounds_applied"] in ("floor", "none")

    assert q["origin"] == "JFK"
    assert q["destination"] == "LAX"
    assert q["month"] == 1

    if not is_synthetic:
        TOL = 1e-3

        assert abs(q["triprisk"] - 0.2529) < TOL, f"TripRisk {q['triprisk']}"
        assert abs(q["components"]["airport_traffic"] - 0.2797) < TOL
        assert abs(q["components"]["route_congestion"] - 0.3247) < TOL
        assert abs(q["components"]["weather"] - 0.5466) < TOL
        assert abs(q["components"]["historical_delay"] - 0.1175) < TOL
        assert abs(q["components"]["mechanical"] - 0.1697) < TOL

        assert abs(q["p_severe_delay"] - 0.0183) < TOL, f"p_severe {q['p_severe_delay']}"
        assert abs(q["p_cancel"] - 0.0210) < TOL, f"p_cancel {q['p_cancel']}"

        assert abs(q["p_claim_final"] - 0.039) < 0.005, f"p_claim_final {q['p_claim_final']}"

        assert abs(q["final_premium"] - 11.31) < 0.50, f"Premium {q['final_premium']}"
        assert q["bounds_applied"] == "none", f"Bounds: {q['bounds_applied']}"

        assert abs(q["ticket_price"] - 313.72) < 2.0
        assert q["premium_pct_of_ticket"] < 15.0, "Premium should be reasonable % of ticket"

        assert abs(q["technical_premium"] - q["final_premium"]) < 0.10

        assert q["freq_source"] == "ml_model"
        label = "PASSED (real data, frozen values)"
    else:
        label = "PASSED (synthetic data, structural checks only)"

    print(f"\nGolden test {label}:")
    print(f"  TripRisk={q['triprisk']:.4f}")
    print(f"  P(claim)={q['p_claim_final']:.4f} (base={q['p_claim_base']:.4f}, wx_boost={q['weather_boost']:.4f})")
    print(f"  Technical=${q['technical_premium']:.2f} → Final=${q['final_premium']:.2f} [{q['bounds_applied']}]")

if __name__ == "__main__":
    test_jfk_lax_january()
    print("\nAll golden tests passed.")
