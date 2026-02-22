"""
metrics.py — Compute network centrality metrics for the aviation graph.

Metrics computed:
- Degree centrality
- Betweenness centrality (approximate for large graphs)
- PageRank

All metrics are normalized to [0, 1].
"""

import networkx as nx
import pandas as pd
import numpy as np

BETWEENNESS_APPROX_THRESHOLD = 500
BETWEENNESS_SAMPLE_K = 200

def compute_degree_centrality(G):
    """Compute degree centrality for all nodes.

    Returns
    -------
    dict : {node: centrality_value}  (already 0-1 from NetworkX)
    """
    return nx.degree_centrality(G)

def compute_betweenness_centrality(G):
    """Compute betweenness centrality. Uses approximation for large graphs.

    Returns
    -------
    dict : {node: centrality_value}  (0-1 normalized)
    """
    n = G.number_of_nodes()
    if n > BETWEENNESS_APPROX_THRESHOLD:
        print(f"[metrics] Large graph ({n} nodes) — using approximate betweenness (k={BETWEENNESS_SAMPLE_K})")
        bc = nx.betweenness_centrality(G, k=BETWEENNESS_SAMPLE_K, normalized=True)
    else:
        bc = nx.betweenness_centrality(G, normalized=True)
    return bc

def compute_pagerank(G):
    """Compute PageRank for all nodes.

    Returns
    -------
    dict : {node: pagerank_value}
    """
    return nx.pagerank(G)

def normalize_dict(d):
    """Min-max normalize a dict's values to [0, 1].

    Parameters
    ----------
    d : dict

    Returns
    -------
    dict with same keys, values in [0, 1]
    """
    if not d:
        return d
    values = np.array(list(d.values()))
    vmin, vmax = values.min(), values.max()
    if vmax == vmin:
        return {k: 0.5 for k in d}
    return {k: (v - vmin) / (vmax - vmin) for k, v in d.items()}

def compute_all_metrics(G):
    """Compute all centrality metrics and return as a DataFrame.

    Parameters
    ----------
    G : nx.Graph

    Returns
    -------
    pd.DataFrame indexed by airport IATA code, with columns:
        degree_centrality, betweenness_centrality, pagerank
        (all normalized to 0-1)
    """
    print("[metrics] Computing degree centrality...")
    dc = normalize_dict(compute_degree_centrality(G))

    print("[metrics] Computing betweenness centrality...")
    bc = normalize_dict(compute_betweenness_centrality(G))

    print("[metrics] Computing PageRank...")
    pr = normalize_dict(compute_pagerank(G))

    df = pd.DataFrame({
        "degree_centrality": pd.Series(dc),
        "betweenness_centrality": pd.Series(bc),
        "pagerank": pd.Series(pr),
    })
    df.index.name = "airport"
    print(f"[metrics] Metrics computed for {len(df)} airports")
    return df
