"""
build_graph.py — Construct a NetworkX graph from airport and route data.

Graph structure:
- Nodes: airports (keyed by IATA code)
  Attributes: name, city, country, state, latitude, longitude
- Edges: routes between airports (undirected)
  Attributes: airlines (set), flight_count (total flights on route)

The graph is undirected — a route A->B and B->A are the same edge.
"""

import networkx as nx
import pandas as pd

def build_aviation_graph(airports_df, routes_df):
    """Build an undirected aviation network graph.

    Parameters
    ----------
    airports_df : pd.DataFrame
        Must have columns: iata, name, city, country, latitude, longitude.
        Optional: state.
    routes_df : pd.DataFrame
        Must have columns: src_airport, dst_airport.
        Optional: airline, flight_count.

    Returns
    -------
    nx.Graph
        Undirected graph with airport nodes and route edges.
    """
    G = nx.Graph()

    for _, row in airports_df.iterrows():
        G.add_node(row["iata"], **{
            "name": row.get("name", ""),
            "city": row.get("city", ""),
            "country": row.get("country", ""),
            "state": row.get("state", ""),
            "latitude": row.get("latitude", 0.0),
            "longitude": row.get("longitude", 0.0),
        })

    edge_data = {}
    for _, row in routes_df.iterrows():
        src, dst = row["src_airport"], row["dst_airport"]
        edge_key = tuple(sorted([src, dst]))
        if edge_key not in edge_data:
            edge_data[edge_key] = {"airlines": set(), "flight_count": 0}
        airline = row.get("airline", "")
        if pd.notna(airline) and airline:
            edge_data[edge_key]["airlines"].add(str(airline))
        edge_data[edge_key]["flight_count"] += int(row.get("flight_count", 1))

    for (u, v), data in edge_data.items():
        if G.has_node(u) and G.has_node(v):
            G.add_edge(u, v, **data)

    print(f"[build_graph] Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    return G

def get_graph_summary(G):
    """Return a dict with basic graph statistics."""
    components = list(nx.connected_components(G))
    largest_cc = max(components, key=len) if components else set()
    degrees = dict(G.degree())

    return {
        "num_nodes": G.number_of_nodes(),
        "num_edges": G.number_of_edges(),
        "num_connected_components": len(components),
        "largest_component_size": len(largest_cc),
        "density": nx.density(G),
        "avg_degree": sum(degrees.values()) / max(G.number_of_nodes(), 1),
        "max_degree": max(degrees.values()) if degrees else 0,
        "max_degree_airport": max(degrees, key=degrees.get) if degrees else "",
    }
