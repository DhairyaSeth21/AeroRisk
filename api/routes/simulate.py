import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from api import pipeline
from api.routes.quote import _sanitize
from src.quote import explain_trip_quote

router = APIRouter()

class SimulateRequest(BaseModel):
    origin: str
    destination: str
    month: int
    congestion_mult: Optional[float] = None
    weather_mult: Optional[float] = None

@router.post("/simulate")
def run_simulation(req: SimulateRequest):
    if req.origin == req.destination:
        raise HTTPException(status_code=400, detail="Origin and destination must be different.")
    if req.origin not in pipeline.airports:
        raise HTTPException(status_code=400, detail=f"Unknown airport: {req.origin}")
    if req.destination not in pipeline.airports:
        raise HTTPException(status_code=400, detail=f"Unknown airport: {req.destination}")
    if not (1 <= req.month <= 12):
        raise HTTPException(status_code=400, detail="Month must be 1-12.")

    baseline = explain_trip_quote(
        pipeline.G, pipeline.airport_risk,
        req.origin, req.destination, req.month,
        delay_stats=pipeline.delay_stats,
        metrics_df=pipeline.metrics_df,
        ml_models=None,
    )
    cached_weather = baseline["weather_data"]

    has_congestion = req.congestion_mult is not None and req.congestion_mult != 1.0
    has_weather = req.weather_mult is not None and req.weather_mult != 1.0

    scenarios = {}

    if has_congestion:
        cong = explain_trip_quote(
            pipeline.G, pipeline.airport_risk,
            req.origin, req.destination, req.month,
            delay_stats=pipeline.delay_stats,
            metrics_df=pipeline.metrics_df,
            ml_models=None,
            congestion_overrides={req.origin: req.congestion_mult},
            weather_data_override=cached_weather,
        )
        scenarios["congestion"] = _pick_fields(cong)

    if has_weather:
        wthr = explain_trip_quote(
            pipeline.G, pipeline.airport_risk,
            req.origin, req.destination, req.month,
            delay_stats=pipeline.delay_stats,
            metrics_df=pipeline.metrics_df,
            ml_models=None,
            weather_multiplier=req.weather_mult,
            weather_data_override=cached_weather,
        )
        scenarios["weather"] = _pick_fields(wthr)

    if has_congestion and has_weather:
        combined = explain_trip_quote(
            pipeline.G, pipeline.airport_risk,
            req.origin, req.destination, req.month,
            delay_stats=pipeline.delay_stats,
            metrics_df=pipeline.metrics_df,
            ml_models=None,
            congestion_overrides={req.origin: req.congestion_mult},
            weather_multiplier=req.weather_mult,
            weather_data_override=cached_weather,
        )
        scenarios["combined"] = _pick_fields(combined)

    return _sanitize({
        "baseline": _pick_fields(baseline),
        "scenarios": scenarios,
    })

def _pick_fields(q):
    """Extract the subset of fields needed for the simulator UI."""
    return {
        "triprisk": q["triprisk"],
        "components": q["components"],
        "weights": q["weights"],
        "p_claim_final": q["p_claim_final"],
        "p_severe_delay": q["p_severe_delay"],
        "p_cancel": q["p_cancel"],
        "final_premium": q["final_premium"],
        "expected_payout": q["expected_payout"],
        "expected_loss": q["expected_loss"],
        "season": q["season"],
    }
