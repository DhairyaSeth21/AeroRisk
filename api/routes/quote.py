import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api import pipeline
from src.quote import explain_trip_quote
from src.pricing import estimate_claim_frequency

router = APIRouter()

MONTH_NAMES = ["", "January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December"]

class QuoteRequest(BaseModel):
    origin: str
    destination: str
    month: int
    flat_price: float = 20.0

def _compute_why_drivers(q):
    """Return top 3 human-readable risk driver explanations."""
    comp = q["components"]
    w = q["weights"]
    origin = q["origin"]
    destination = q["destination"]
    month = q["month"]
    month_name = MONTH_NAMES[month] if 1 <= month <= 12 else "Unknown"

    driver_info = {
        "weather": {
            "weighted": comp["weather"] * w["weather"],
            "high": f"Seasonal weather risk is elevated in {month_name} — storms, snow, or wind increase disruption likelihood.",
            "low": f"Mild seasonal weather in {month_name} — low storm and snow risk on this route.",
        },
        "route_congestion": {
            "weighted": comp["route_congestion"] * w["route_congestion"],
            "high": f"This route depends on high-traffic hubs ({origin}/{destination}), increasing cascade risk when delays compound.",
            "low": f"{origin}→{destination} isn't a heavily contested corridor — lower congestion risk.",
        },
        "historical_delay": {
            "weighted": comp["historical_delay"] * w["historical_delay"],
            "high": "Historically higher severe delays and cancellations on this route based on BTS flight data.",
            "low": "Solid on-time history — this route performs better than most based on 7M actual flights.",
        },
        "airport_traffic": {
            "weighted": comp["airport_traffic"] * w["airport_traffic"],
            "high": f"Heavy airport traffic — {origin} and/or {destination} handle high volumes, amplifying disruption.",
            "low": "Manageable traffic volume — neither airport is severely overloaded.",
        },
        "mechanical": {
            "weighted": comp["mechanical"] * w["mechanical"],
            "high": "Elevated mechanical and carrier delay risk on this route.",
            "low": "Normal mechanical and carrier risk — nothing unusual.",
        },
    }

    sorted_drivers = sorted(driver_info.items(), key=lambda x: x[1]["weighted"], reverse=True)
    top3 = sorted_drivers[:3]

    drivers = []
    for key, info in top3:
        raw = comp[key]
        drivers.append(info["high"] if raw > 0.4 else info["low"])
    return drivers

def _compute_ml_impact(q):
    """Compute formula-based baseline vs ML prediction delta."""
    ml_pred = q.get("ml_prediction")
    if ml_pred is None:
        return None

    formula_freq = estimate_claim_frequency(
        q["trip_result"],
        delay_stats=pipeline.delay_stats,
        weather_risk_live=q.get("weather_data"),
        metrics_df=pipeline.metrics_df,
    )

    return {
        "formula_p_severe": formula_freq["p_severe_delay"],
        "formula_p_cancel": formula_freq["p_cancel"],
        "formula_p_claim": formula_freq["p_claim"],
        "ml_p_severe": ml_pred["p_severe_delay"],
        "ml_p_cancel": ml_pred["p_cancel"],
        "ml_p_claim": ml_pred["p_claim"],
        "delta_p_claim": round(ml_pred["p_claim"] - formula_freq["p_claim"], 4),
        "delta_p_severe": round(ml_pred["p_severe_delay"] - formula_freq["p_severe_delay"], 4),
        "delta_p_cancel": round(ml_pred["p_cancel"] - formula_freq["p_cancel"], 4),
    }

def _sanitize(obj):
    """Recursively convert numpy types to native Python for JSON serialization."""
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, set):
        return list(obj)
    return obj

@router.post("/quote")
def get_quote(req: QuoteRequest):
    if req.origin == req.destination:
        raise HTTPException(status_code=400, detail="Origin and destination must be different.")
    if req.origin not in pipeline.airports:
        raise HTTPException(status_code=400, detail=f"Unknown airport: {req.origin}")
    if req.destination not in pipeline.airports:
        raise HTTPException(status_code=400, detail=f"Unknown airport: {req.destination}")
    if not (1 <= req.month <= 12):
        raise HTTPException(status_code=400, detail="Month must be 1-12.")

    q = explain_trip_quote(
        pipeline.G, pipeline.airport_risk,
        req.origin, req.destination, req.month,
        delay_stats=pipeline.delay_stats,
        metrics_df=pipeline.metrics_df,
        ml_models=pipeline.ml_models,
    )

    pct = float(np.searchsorted(pipeline.risk_distribution, q["triprisk"], side="right"))
    pct = pct / len(pipeline.risk_distribution) * 100
    pct = min(pct, 99.9)
    q["percentile"] = round(pct, 1)

    q["why_drivers"] = _compute_why_drivers(q)

    q["ml_impact"] = _compute_ml_impact(q)

    q["flat_price"] = req.flat_price
    gap = req.flat_price - q["final_premium"]
    q["pricing_gap"] = round(gap, 2)

    return _sanitize(q)
