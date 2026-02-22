"""
ml_model.py — ML-based disruption prediction for any airport pair.

Trains a GradientBoostingClassifier on 7M BTS flight rows to predict:
  1. P(severe delay >3hrs) — for claim frequency
  2. P(cancellation) — for claim frequency

And a GradientBoostingRegressor to predict:
  3. Expected delay minutes — for severity calibration

Features per flight (23):
  - Origin airport stats (avg_dep_delay, cancel_rate, delay_score, degree_centrality, betweenness) × 9
  - Destination airport stats (same) × 9
  - Month (cyclical sin/cos encoding) × 2
  - Distance × 1
  - weather_risk — dynamic: seasonal weather disruption risk (0-1)
  - congestion_risk — dynamic: route congestion level (0-1)

The weather_risk and congestion_risk features are DYNAMIC: they change when
What-If scenarios modify weather severity or congestion levels. This lets the
ML model naturally predict different disruption probabilities for scenarios
without any hand-tuned formula multipliers.

Generalizes to unseen airports via airport-level features (centrality, delay stats).
"""

import os
import pickle
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "models")

MODEL_VERSION = 4

_MONTH_SEASON_RISK = {
    1: 0.85, 2: 0.85, 3: 0.40, 4: 0.40, 5: 0.40,
    6: 0.65, 7: 0.65, 8: 0.65, 9: 0.30, 10: 0.30, 11: 0.30, 12: 0.85,
}

def build_training_features(flights_df, delay_stats, metrics_df):
    """Build feature matrix from raw flight data + precomputed stats.

    Parameters
    ----------
    flights_df : pd.DataFrame
        Raw flight data (7M rows). Must have: origin, dest, month, distance,
        dep_delay, cancelled, weather_delay, nas_delay.
    delay_stats : dict
        Output of compute_delay_stats(). Has airport_stats, route_stats.
    metrics_df : pd.DataFrame
        Network centrality metrics indexed by airport IATA.

    Returns
    -------
    X : pd.DataFrame — feature matrix
    y_severe : np.array — binary: 1 if dep_delay > 180 min
    y_cancel : np.array — binary: 1 if cancelled
    y_delay_min : np.array — actual delay in minutes (clipped)
    """
    airport_stats = delay_stats["airport_stats"]

    airport_features = {}
    for iata in airport_stats.index:
        row = airport_stats.loc[iata]
        feat = {
            "avg_dep_delay": row.get("avg_dep_delay", 10.0),
            "avg_weather_delay": row.get("avg_weather_delay", 2.0),
            "avg_nas_delay": row.get("avg_nas_delay", 3.0),
            "avg_carrier_delay": row.get("avg_carrier_delay", 5.0),
            "cancel_rate": row.get("cancel_rate", 0.02),
            "delay_score": row.get("delay_score", 0.5),
        }
        if metrics_df is not None and iata in metrics_df.index:
            feat["degree_centrality"] = metrics_df.loc[iata, "degree_centrality"]
            feat["betweenness_centrality"] = metrics_df.loc[iata, "betweenness_centrality"]
            feat["pagerank"] = metrics_df.loc[iata, "pagerank"]
        else:
            feat["degree_centrality"] = 0.0
            feat["betweenness_centrality"] = 0.0
            feat["pagerank"] = 0.0
        airport_features[iata] = feat

    def get_airport_feat(iata, prefix):
        feat = airport_features.get(iata, {
            "avg_dep_delay": 10.0, "avg_weather_delay": 2.0,
            "avg_nas_delay": 3.0, "avg_carrier_delay": 5.0,
            "cancel_rate": 0.02, "delay_score": 0.5,
            "degree_centrality": 0.0, "betweenness_centrality": 0.0,
            "pagerank": 0.0,
        })
        return {f"{prefix}_{k}": v for k, v in feat.items()}

    if len(flights_df) > 500000:
        sample = flights_df.sample(n=500000, random_state=42).reset_index(drop=True)
        print(f"[ml_model] Sampled 500,000 / {len(flights_df):,} flights for training")
    else:
        sample = flights_df.reset_index(drop=True)
        print(f"[ml_model] Using all {len(sample):,} flights for training")

    feat_cols = ["avg_dep_delay", "avg_weather_delay", "avg_nas_delay",
                 "avg_carrier_delay", "cancel_rate", "delay_score",
                 "degree_centrality", "betweenness_centrality", "pagerank"]

    feat_df = pd.DataFrame.from_dict(airport_features, orient="index")
    feat_df.index.name = "iata"

    defaults = pd.Series({
        "avg_dep_delay": 10.0, "avg_weather_delay": 2.0,
        "avg_nas_delay": 3.0, "avg_carrier_delay": 5.0,
        "cancel_rate": 0.02, "delay_score": 0.5,
        "degree_centrality": 0.0, "betweenness_centrality": 0.0,
        "pagerank": 0.0,
    })

    origin_feats = sample[["origin"]].merge(
        feat_df, left_on="origin", right_index=True, how="left"
    )[feat_cols].fillna(defaults)
    origin_feats.columns = [f"orig_{c}" for c in feat_cols]

    dest_feats = sample[["dest"]].merge(
        feat_df, left_on="dest", right_index=True, how="left"
    )[feat_cols].fillna(defaults)
    dest_feats.columns = [f"dest_{c}" for c in feat_cols]

    month_vals = sample["month"].values
    month_sin = np.sin(2 * np.pi * month_vals / 12)
    month_cos = np.cos(2 * np.pi * month_vals / 12)
    distance = sample["distance"].fillna(1000).values

    X = pd.concat([
        origin_feats.reset_index(drop=True),
        dest_feats.reset_index(drop=True),
    ], axis=1)
    X["month_sin"] = month_sin
    X["month_cos"] = month_cos
    X["distance"] = distance

    X["weather_risk"] = sample["month"].map(_MONTH_SEASON_RISK).values

    orig_risk = (
        origin_feats["orig_degree_centrality"].values * 0.3
        + origin_feats["orig_betweenness_centrality"].values * 0.5
        + origin_feats["orig_pagerank"].values * 0.2
    )
    dest_risk = (
        dest_feats["dest_degree_centrality"].values * 0.3
        + dest_feats["dest_betweenness_centrality"].values * 0.5
        + dest_feats["dest_pagerank"].values * 0.2
    )
    airline_proxy = np.clip(
        (origin_feats["orig_degree_centrality"].values
         + dest_feats["dest_degree_centrality"].values) * 0.15,
        0, 0.3,
    )
    structural_congestion = np.clip(
        0.5 * orig_risk + 0.5 * dest_risk + airline_proxy, 0, 1
    )

    nas_col = "nas_delay" if "nas_delay" in sample.columns else None
    if nas_col is not None:
        monthly_nas = sample.groupby(["origin", "month"])[nas_col].transform("mean")
        operational_congestion = np.clip(monthly_nas.values / 10.0, 0, 1)
        print(f"[ml_model] Operational congestion (NAS delay): "
              f"min={operational_congestion.min():.3f}, "
              f"max={operational_congestion.max():.3f}, "
              f"mean={operational_congestion.mean():.3f}")
    else:
        operational_congestion = np.zeros(len(sample))
        print("[ml_model] WARNING: nas_delay not found, using structural congestion only")

    rng = np.random.RandomState(42)
    noise = rng.uniform(-0.15, 0.15, size=len(sample))

    X["congestion_risk"] = np.clip(
        0.40 * structural_congestion
        + 0.40 * operational_congestion
        + 0.20 * np.clip(structural_congestion + noise, 0, 1),
        0, 1,
    )

    print(f"[ml_model] congestion_risk (v4): "
          f"min={X['congestion_risk'].min():.3f}, "
          f"max={X['congestion_risk'].max():.3f}, "
          f"mean={X['congestion_risk'].mean():.3f}, "
          f"std={X['congestion_risk'].std():.3f}")
    print(f"[ml_model] Dynamic features added: weather_risk, congestion_risk")

    y_severe = (sample["dep_delay"].fillna(0) > 180).astype(int).values
    y_cancel = (sample["cancelled"].fillna(0) > 0.5).astype(int).values
    y_delay_min = sample["dep_delay"].fillna(0).clip(0, 600).values

    print(f"[ml_model] Features: {X.shape[1]}, Samples: {X.shape[0]}")
    print(f"[ml_model] Severe delay rate: {y_severe.mean():.3%}, Cancel rate: {y_cancel.mean():.3%}")
    print(f"[ml_model] Avg delay: {y_delay_min.mean():.1f} min")

    return X, y_severe, y_cancel, y_delay_min

def train_models(X, y_severe, y_cancel, y_delay_min):
    """Train disruption prediction models.

    Returns
    -------
    dict with keys: severe_model, cancel_model, delay_model, feature_names, metrics
    """
    feature_names = list(X.columns)

    X_train, X_test, ys_train, ys_test, yc_train, yc_test, yd_train, yd_test = \
        train_test_split(X, y_severe, y_cancel, y_delay_min,
                         test_size=0.2, random_state=42)

    print("[ml_model] Training severe delay classifier (GBM)...")
    severe_clf = GradientBoostingClassifier(
        n_estimators=200, max_depth=5, learning_rate=0.1,
        subsample=0.8, random_state=42,
    )
    severe_clf.fit(X_train, ys_train)
    ys_prob = severe_clf.predict_proba(X_test)[:, 1]
    severe_baseline = 1 - ys_test.mean()
    severe_roc_auc = roc_auc_score(ys_test, ys_prob)
    severe_pr_auc = average_precision_score(ys_test, ys_prob)
    severe_brier = brier_score_loss(ys_test, ys_prob)
    print(f"[ml_model]   Baseline acc (always-no): {severe_baseline:.4f}")
    print(f"[ml_model]   ROC-AUC: {severe_roc_auc:.4f}  |  PR-AUC: {severe_pr_auc:.4f}  |  Brier: {severe_brier:.4f}")

    print("[ml_model] Training cancellation classifier (GBM)...")
    cancel_clf = GradientBoostingClassifier(
        n_estimators=200, max_depth=5, learning_rate=0.1,
        subsample=0.8, random_state=42,
    )
    cancel_clf.fit(X_train, yc_train)
    yc_prob = cancel_clf.predict_proba(X_test)[:, 1]
    cancel_baseline = 1 - yc_test.mean()
    cancel_roc_auc = roc_auc_score(yc_test, yc_prob)
    cancel_pr_auc = average_precision_score(yc_test, yc_prob)
    cancel_brier = brier_score_loss(yc_test, yc_prob)
    print(f"[ml_model]   Baseline acc (always-no): {cancel_baseline:.4f}")
    print(f"[ml_model]   ROC-AUC: {cancel_roc_auc:.4f}  |  PR-AUC: {cancel_pr_auc:.4f}  |  Brier: {cancel_brier:.4f}")

    print("[ml_model] Training delay regressor (GBM)...")
    delay_reg = GradientBoostingRegressor(
        n_estimators=200, max_depth=5, learning_rate=0.1,
        subsample=0.8, random_state=42,
    )
    delay_reg.fit(X_train, yd_train)
    delay_r2 = delay_reg.score(X_test, yd_test)
    print(f"[ml_model]   R² score: {delay_r2:.4f}")

    importances = severe_clf.feature_importances_
    top_features = sorted(zip(feature_names, importances), key=lambda x: -x[1])[:10]
    print("[ml_model] Top 10 features (severe delay):")
    for name, imp in top_features:
        print(f"    {name}: {imp:.4f}")

    return {
        "version": MODEL_VERSION,
        "severe_model": severe_clf,
        "cancel_model": cancel_clf,
        "delay_model": delay_reg,
        "feature_names": feature_names,
        "metrics": {
            "severe_roc_auc": round(severe_roc_auc, 4),
            "severe_pr_auc": round(severe_pr_auc, 4),
            "severe_brier": round(severe_brier, 4),
            "severe_baseline_acc": round(severe_baseline, 4),
            "cancel_roc_auc": round(cancel_roc_auc, 4),
            "cancel_pr_auc": round(cancel_pr_auc, 4),
            "cancel_brier": round(cancel_brier, 4),
            "cancel_baseline_acc": round(cancel_baseline, 4),
            "delay_r2": round(delay_r2, 4),
        },
    }

def save_models(models, model_dir=MODEL_DIR):
    """Save trained models to disk."""
    os.makedirs(model_dir, exist_ok=True)
    path = os.path.join(model_dir, "disruption_models.pkl")
    with open(path, "wb") as f:
        pickle.dump(models, f)
    print(f"[ml_model] Models saved to {path}")
    return path

def load_models(model_dir=MODEL_DIR):
    """Load trained models from disk. Returns None if version mismatch (forces retrain)."""
    path = os.path.join(model_dir, "disruption_models.pkl")
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        models = pickle.load(f)
    if models.get("version", 1) < MODEL_VERSION:
        print(f"[ml_model] Model version {models.get('version', 1)} < {MODEL_VERSION}, retraining needed")
        return None
    print(f"[ml_model] Models v{models.get('version', 1)} loaded from {path}")
    return models

def predict_disruption(models, origin, destination, month, distance,
                        delay_stats, metrics_df,
                        weather_risk=None, congestion_risk=None):
    """Predict disruption probabilities for any airport pair.

    Parameters
    ----------
    models : dict
        Output of train_models() or load_models().
    origin, destination : str
        IATA codes.
    month : int
        Travel month (1-12).
    distance : float
        Route distance in miles.
    delay_stats : dict
        Historical delay statistics.
    metrics_df : pd.DataFrame
        Network centrality metrics.
    weather_risk : float, optional
        Override weather risk (0-1). If None, uses seasonal heuristic.
        Pass trip_result["weather_risk"] for live weather or scenario values.
    congestion_risk : float, optional
        Override congestion risk (0-1). If None, computes from degree centrality.
        Pass trip_result["route_congestion_risk"] for scenario values.

    Returns
    -------
    dict with keys:
        p_severe_delay : float — probability of >3hr delay
        p_cancel : float — probability of cancellation
        expected_delay_min : float — predicted delay in minutes
        p_claim : float — P(severe delay or cancellation)
    """
    airport_stats = delay_stats["airport_stats"]

    def get_feat(iata, prefix):
        if iata in airport_stats.index:
            row = airport_stats.loc[iata]
            feat = {
                f"{prefix}_avg_dep_delay": row.get("avg_dep_delay", 10.0),
                f"{prefix}_avg_weather_delay": row.get("avg_weather_delay", 2.0),
                f"{prefix}_avg_nas_delay": row.get("avg_nas_delay", 3.0),
                f"{prefix}_avg_carrier_delay": row.get("avg_carrier_delay", 5.0),
                f"{prefix}_cancel_rate": row.get("cancel_rate", 0.02),
                f"{prefix}_delay_score": row.get("delay_score", 0.5),
            }
        else:
            feat = {
                f"{prefix}_avg_dep_delay": 10.0,
                f"{prefix}_avg_weather_delay": 2.0,
                f"{prefix}_avg_nas_delay": 3.0,
                f"{prefix}_avg_carrier_delay": 5.0,
                f"{prefix}_cancel_rate": 0.02,
                f"{prefix}_delay_score": 0.5,
            }
        if metrics_df is not None and iata in metrics_df.index:
            feat[f"{prefix}_degree_centrality"] = metrics_df.loc[iata, "degree_centrality"]
            feat[f"{prefix}_betweenness_centrality"] = metrics_df.loc[iata, "betweenness_centrality"]
            feat[f"{prefix}_pagerank"] = metrics_df.loc[iata, "pagerank"]
        else:
            feat[f"{prefix}_degree_centrality"] = 0.0
            feat[f"{prefix}_betweenness_centrality"] = 0.0
            feat[f"{prefix}_pagerank"] = 0.0
        return feat

    orig_feat = get_feat(origin, "orig")
    dest_feat = get_feat(destination, "dest")

    if weather_risk is None:
        weather_risk = _MONTH_SEASON_RISK.get(month, 0.5)
    if congestion_risk is None:
        congestion_risk = 0.5 * (
            orig_feat.get("orig_degree_centrality", 0.0)
            + dest_feat.get("dest_degree_centrality", 0.0)
        )

    features = {
        **orig_feat,
        **dest_feat,
        "month_sin": np.sin(2 * np.pi * month / 12),
        "month_cos": np.cos(2 * np.pi * month / 12),
        "distance": distance,
        "weather_risk": weather_risk,
        "congestion_risk": congestion_risk,
    }

    X = pd.DataFrame([features])[models["feature_names"]]

    p_severe = models["severe_model"].predict_proba(X)[0, 1]
    p_cancel = models["cancel_model"].predict_proba(X)[0, 1]
    expected_delay = max(models["delay_model"].predict(X)[0], 0)

    p_claim = min(p_severe + p_cancel * (1 - p_severe), 0.50)

    return {
        "p_severe_delay": round(float(p_severe), 4),
        "p_cancel": round(float(p_cancel), 4),
        "expected_delay_min": round(float(expected_delay), 1),
        "p_claim": round(float(p_claim), 4),
        "model_source": "ml",
        "weather_risk_input": round(float(weather_risk), 4),
        "congestion_risk_input": round(float(congestion_risk), 4),
    }
