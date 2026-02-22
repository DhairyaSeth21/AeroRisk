"""
test_api.py — Golden contract test for FastAPI endpoints.
Verifies that the API returns the same values as the Streamlit golden test.
Must pass BEFORE any frontend work begins.

Run: python -m pytest tests/test_api.py -v
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
from api.main import app
from api import pipeline

if pipeline.G is None:
    pipeline.load()

client = TestClient(app)

def test_airports_endpoint():
    r = client.get("/api/airports")
    assert r.status_code == 200
    airports = r.json()["airports"]
    assert len(airports) > 300
    assert "JFK" in airports
    assert "LAX" in airports
    assert "ATL" in airports
    assert airports == sorted(airports)

def test_quote_jfk_lax_january():
    """Golden contract: JFK→LAX January must match frozen values."""
    r = client.post("/api/quote", json={
        "origin": "JFK",
        "destination": "LAX",
        "month": 1,
        "flat_price": 20.0,
    })
    assert r.status_code == 200
    q = r.json()

    required = [
        "triprisk", "components", "weights", "p_severe_delay", "p_cancel",
        "p_claim_final", "final_premium", "ticket_price", "expected_payout",
        "expected_loss", "loadings", "payout_scenarios", "bounds_applied",
        "origin", "destination", "month", "percentile", "why_drivers",
        "pricing_gap", "flat_price", "freq_source",
    ]
    for key in required:
        assert key in q, f"Missing key: {key}"

    assert abs(q["triprisk"] - 0.2529) < 0.001, f"triprisk: {q['triprisk']}"
    assert abs(q["p_severe_delay"] - 0.0183) < 0.001, f"p_severe: {q['p_severe_delay']}"
    assert abs(q["p_cancel"] - 0.0210) < 0.001, f"p_cancel: {q['p_cancel']}"

    assert abs(q["p_claim_final"] - 0.039) < 0.005, f"p_claim_final: {q['p_claim_final']}"
    assert abs(q["final_premium"] - 11.31) < 0.50, f"premium: {q['final_premium']}"

    assert abs(q["ticket_price"] - 313.72) < 10.0, f"ticket: {q['ticket_price']}"

    assert q["freq_source"] == "ml_model"
    assert q["bounds_applied"] == "none"
    assert q["origin"] == "JFK"
    assert q["destination"] == "LAX"
    assert q["month"] == 1

    for comp in ["airport_traffic", "route_congestion", "weather", "historical_delay", "mechanical"]:
        assert comp in q["components"]
        assert 0 <= q["components"][comp] <= 1

    assert 0 < q["percentile"] < 100

    assert len(q["why_drivers"]) == 3
    assert all(isinstance(d, str) and len(d) > 10 for d in q["why_drivers"])

    assert abs(q["pricing_gap"] - (20.0 - q["final_premium"])) < 0.01

def test_quote_validation():
    """Same origin/dest should fail."""
    r = client.post("/api/quote", json={
        "origin": "JFK", "destination": "JFK", "month": 1,
    })
    assert r.status_code == 400

    """Invalid airport should fail."""
    r = client.post("/api/quote", json={
        "origin": "ZZZ", "destination": "LAX", "month": 1,
    })
    assert r.status_code == 400

    """Invalid month should fail."""
    r = client.post("/api/quote", json={
        "origin": "JFK", "destination": "LAX", "month": 13,
    })
    assert r.status_code == 400
