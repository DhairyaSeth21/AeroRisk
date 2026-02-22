import numpy as np
from fastapi import APIRouter, HTTPException
from api import pipeline
from api.routes.quote import _sanitize

router = APIRouter()

@router.get("/dashboard")
def get_dashboard():
    """Precomputed dashboard data: top risky airports, routes, scatter, distribution."""
    top_airports = []
    for code, risk in pipeline.airport_risk.sort_values(ascending=False).head(10).items():
        row = {"airport": str(code), "risk": float(risk)}
        if code in pipeline.delay_stats["airport_stats"].index:
            s = pipeline.delay_stats["airport_stats"].loc[code]
            row["avg_delay"] = round(float(s.get("avg_dep_delay", 0)), 1)
            row["cancel_pct"] = round(float(s.get("cancel_rate", 0)) * 100, 2)
            row["flights"] = int(s.get("total_flights", 0))
        top_airports.append(row)

    top_routes = []
    rr = pipeline.route_risk_df.sort_values("route_risk", ascending=False).head(10)
    for _, r in rr.iterrows():
        top_routes.append({
            "src": str(r["src"]),
            "dst": str(r["dst"]),
            "risk": round(float(r["route_risk"]), 4),
            "airlines": len(r["airlines"]) if "airlines" in r and isinstance(r["airlines"], set) else int(r.get("airlines", 0)),
        })

    scatter = []
    for code in pipeline.airports:
        if code not in pipeline.delay_stats["airport_stats"].index:
            continue
        if code not in pipeline.metrics_df.index:
            continue
        s = pipeline.delay_stats["airport_stats"].loc[code]
        m = pipeline.metrics_df.loc[code]
        risk_val = float(pipeline.airport_risk[code]) if code in pipeline.airport_risk.index else 0
        scatter.append({
            "airport": str(code),
            "betweenness": round(float(m.get("betweenness_centrality", 0)), 4),
            "degree": round(float(m.get("degree_centrality", 0)), 4),
            "delay": round(float(s.get("avg_dep_delay", 0)), 1),
            "cancel": round(float(s.get("cancel_rate", 0)) * 100, 2),
            "flights": int(s.get("total_flights", 0)),
            "risk": round(risk_val, 4),
        })

    risks = [float(pipeline.airport_risk[c]) for c in pipeline.airports if c in pipeline.airport_risk.index]
    risks.sort()

    return _sanitize({
        "top_airports": top_airports,
        "top_routes": top_routes,
        "scatter": scatter,
        "risk_stats": {
            "total_airports": len(risks),
            "median": round(float(np.median(risks)), 4) if risks else 0,
            "p95": round(float(np.percentile(risks, 95)), 4) if risks else 0,
            "max": round(float(max(risks)), 4) if risks else 0,
            "min": round(float(min(risks)), 4) if risks else 0,
        },
    })

@router.get("/airport/{code}")
def get_airport(code: str):
    """Single airport detail: risk, centrality, delay stats, radar profile."""
    code = code.upper()
    if code not in pipeline.airports:
        raise HTTPException(status_code=404, detail=f"Unknown airport: {code}")

    result = {"airport": code}

    result["risk"] = round(float(pipeline.airport_risk[code]), 4) if code in pipeline.airport_risk.index else 0

    if code in pipeline.metrics_df.index:
        m = pipeline.metrics_df.loc[code]
        result["centrality"] = {
            "betweenness": round(float(m.get("betweenness_centrality", 0)), 4),
            "degree": round(float(m.get("degree_centrality", 0)), 4),
            "pagerank": round(float(m.get("pagerank", 0)), 6),
        }
    else:
        result["centrality"] = {"betweenness": 0, "degree": 0, "pagerank": 0}

    if code in pipeline.delay_stats["airport_stats"].index:
        s = pipeline.delay_stats["airport_stats"].loc[code]
        result["delay_stats"] = {
            "avg_dep_delay": round(float(s.get("avg_dep_delay", 0)), 1),
            "avg_arr_delay": round(float(s.get("avg_arr_delay", 0)), 1),
            "avg_weather_delay": round(float(s.get("avg_weather_delay", 0)), 1),
            "avg_carrier_delay": round(float(s.get("avg_carrier_delay", 0)), 1),
            "cancel_rate": round(float(s.get("cancel_rate", 0)) * 100, 2),
            "pct_delayed": round(float(s.get("pct_delayed", 0)) * 100, 1),
            "total_flights": int(s.get("total_flights", 0)),
        }
    else:
        result["delay_stats"] = None

    neighbors = list(pipeline.G.neighbors(code)) if code in pipeline.G else []
    result["connections"] = len(neighbors)

    return _sanitize(result)
