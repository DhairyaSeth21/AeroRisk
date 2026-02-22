"""
Pipeline loader — loads all data, graph, metrics, ML models once at startup.
Stores everything in module-level globals accessed by route handlers.
"""

import os
import sys
import random

_airorisk_dir = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, _airorisk_dir)

from src.load_data import load_all
from src.build_graph import build_aviation_graph
from src.metrics import compute_all_metrics
from src.risk_model import compute_airport_risk, compute_route_risk, compute_trip_risk
from src.ml_model import load_models, build_training_features, train_models, save_models

G = None
airport_risk = None
delay_stats = None
metrics_df = None
ml_models = None
airports = None
risk_distribution = None
route_risk_df = None
data = None

def load():
    """Load the full pipeline into module globals. Called once at FastAPI startup."""
    global G, airport_risk, delay_stats, metrics_df, ml_models
    global airports, risk_distribution, route_risk_df, data

    data_dir = os.path.join(_airorisk_dir, "data", "raw")
    data = load_all(data_dir)
    G = build_aviation_graph(data["airports"], data["routes"])
    metrics_df = compute_all_metrics(G)
    airport_risk = compute_airport_risk(metrics_df)
    route_risk_df = compute_route_risk(G, airport_risk)
    ml_models = load_models()
    if ml_models is None and data["flights_df"] is not None:
        X, ys, yc, yd = build_training_features(
            data["flights_df"], data["delay_stats"], metrics_df)
        ml_models = train_models(X, ys, yc, yd)
        save_models(ml_models)
    delay_stats = data["delay_stats"]
    airports = sorted(G.nodes())

    rng = random.Random(42)
    degree_sorted = sorted(G.degree(), key=lambda x: x[1], reverse=True)
    top_airports = [code for code, _ in degree_sorted[:50]]
    distribution = []
    for _ in range(1000):
        a, b = rng.sample(top_airports, 2)
        m = rng.choice([1, 4, 7, 10])
        result = compute_trip_risk(G, airport_risk, a, b, month=m, delay_stats=delay_stats)
        distribution.append(result["trip_risk"])
    risk_distribution = sorted(distribution)
