"""
load_data.py — Load and process real flight delay data + optional airport coordinates.

Primary data source:
  flight_data_2024.csv (BTS TranStats) — 7M rows of US domestic flights with delay breakdowns.
  Columns used: origin, dest, op_unique_carrier, month, dep_delay, arr_delay,
                 weather_delay, nas_delay, carrier_delay, late_aircraft_delay,
                 cancelled, distance, origin_city_name, dest_city_name,
                 origin_state_nm, dest_state_nm

Optional:
  airports.csv (Global Air Transportation Network / OpenFlights) — for lat/lon coordinates.

If real CSVs are missing, falls back to synthetic data for demo.
"""

import os
import pandas as pd
import numpy as np

AIRPORT_COORDS = {
    "ATL": (33.6407, -84.4277), "LAX": (33.9425, -118.4081), "ORD": (41.9742, -87.9073),
    "DFW": (32.8998, -97.0403), "DEN": (39.8561, -104.6737), "JFK": (40.6413, -73.7781),
    "SFO": (37.6213, -122.3790), "SEA": (47.4502, -122.3088), "LAS": (36.0840, -115.1537),
    "MCO": (28.4312, -81.3081), "EWR": (40.6895, -74.1745), "MSP": (44.8848, -93.2223),
    "BOS": (42.3656, -71.0096), "DTW": (42.2124, -83.3534), "PHL": (39.8744, -75.2424),
    "LGA": (40.7769, -73.8740), "FLL": (26.0742, -80.1506), "BWI": (39.1774, -76.6684),
    "SLC": (40.7899, -111.9791), "DCA": (38.8512, -77.0402), "SAN": (32.7338, -117.1933),
    "IAH": (29.9902, -95.3368), "TPA": (27.9756, -82.5333), "PDX": (45.5898, -122.5951),
    "STL": (38.7487, -90.3700), "BNA": (36.1263, -86.6774), "AUS": (30.1975, -97.6664),
    "HNL": (21.3187, -157.9224), "MIA": (25.7959, -80.2870), "OAK": (37.7213, -122.2208),
    "MSY": (29.9934, -90.2580), "RDU": (35.8801, -78.7880), "CLT": (35.2140, -80.9431),
    "SJC": (37.3639, -121.9289), "SMF": (38.6954, -121.5908), "PIT": (40.4919, -80.2329),
    "SAT": (29.5337, -98.4698), "RSW": (26.5362, -81.7552), "CLE": (41.4058, -81.8539),
    "IND": (39.7173, -86.2944), "CMH": (39.9980, -82.8919), "MKE": (42.9472, -87.8966),
    "OGG": (20.8986, -156.4305), "JAX": (30.4941, -81.6879), "SNA": (33.6757, -117.8683),
    "ABQ": (35.0402, -106.6090), "BDL": (41.9389, -72.6832), "BUF": (42.9405, -78.7322),
    "RNO": (39.4991, -119.7681), "OKC": (35.3931, -97.6007), "TUS": (32.1161, -110.9410),
    "ORF": (36.8946, -76.2012), "ONT": (34.0560, -117.6012), "PBI": (26.6832, -80.0956),
    "BUR": (34.2007, -118.3585), "RIC": (37.5052, -77.3197), "MCI": (39.2976, -94.7139),
    "CHS": (32.8986, -80.0405), "GEG": (47.6199, -117.5338), "DAL": (32.8471, -96.8518),
    "HOU": (29.6454, -95.2789), "ELP": (31.8067, -106.3778), "LIT": (34.7294, -92.2243),
    "BOI": (43.5644, -116.2228), "SDF": (38.1744, -85.7360), "TUL": (36.1984, -95.8881),
    "CVG": (39.0489, -84.6678), "ALB": (42.7483, -73.8017), "PVD": (41.7267, -71.4204),
    "GRR": (42.8808, -85.5228), "DSM": (41.5340, -93.6631), "GSP": (34.8957, -82.2189),
    "SYR": (43.1112, -76.1063), "PWM": (43.6462, -70.3093), "ROC": (43.1189, -77.6724),
    "MHT": (42.9326, -71.4357), "SAV": (32.1276, -81.2021), "DAY": (39.9024, -84.2194),
    "MDW": (41.7868, -87.7524), "IAD": (38.9531, -77.4565), "PSP": (33.8303, -116.5067),
    "KOA": (19.7388, -156.0456), "LIH": (21.9760, -159.3390), "ANC": (61.1743, -149.9963),
    "FAI": (64.8151, -147.8561), "JNU": (58.3550, -134.5762),
    "PHX": (33.4373, -112.0078), "MEM": (35.0424, -89.9767), "SRQ": (27.3954, -82.5544),
    "MAF": (31.9425, -102.2019), "ICT": (37.6499, -97.4331), "COS": (38.8058, -104.7000),
    "XNA": (36.2819, -94.3068), "BHM": (33.5629, -86.7535), "GSO": (36.0978, -79.9373),
    "LEX": (38.0365, -84.6059), "HSV": (34.6372, -86.7751), "TYS": (35.8110, -83.9940),
    "AVL": (35.4362, -82.5418), "MYR": (33.6797, -78.9283), "CAK": (40.9161, -81.4422),
    "FAT": (36.7762, -119.7181), "SBN": (41.7087, -86.3173), "FSD": (43.5820, -96.7419),
    "BZN": (45.7776, -111.1530), "MSN": (43.1399, -89.3375), "VPS": (30.4832, -86.5254),
    "PNS": (30.4734, -87.1866), "BTV": (44.4720, -73.1533), "MLI": (41.4485, -90.5075),
    "SGF": (37.2457, -93.3886), "RAP": (44.0453, -103.0574), "FNT": (42.9654, -83.7436),
    "MFE": (26.1758, -98.2386), "CID": (41.8847, -91.7108), "LBB": (33.6636, -101.8228),
    "EVV": (38.0370, -87.5324), "BTR": (30.5333, -91.1496), "SHV": (32.4466, -93.8256),
    "MOB": (30.6914, -88.2428), "AGS": (33.3699, -81.9645), "MGM": (32.3006, -86.3940),
    "FAR": (46.9207, -96.8158), "BIS": (46.7727, -100.7468), "GFK": (47.9493, -97.1762),
}

STATE_LAT = {
    "Alabama": 32.8, "Alaska": 64.2, "Arizona": 34.0, "Arkansas": 35.2,
    "California": 36.8, "Colorado": 39.5, "Connecticut": 41.6, "Delaware": 39.0,
    "Florida": 27.8, "Georgia": 32.2, "Hawaii": 19.9, "Idaho": 44.1,
    "Illinois": 40.6, "Indiana": 40.3, "Iowa": 41.9, "Kansas": 38.5,
    "Kentucky": 37.8, "Louisiana": 30.5, "Maine": 45.3, "Maryland": 39.0,
    "Massachusetts": 42.2, "Michigan": 44.3, "Minnesota": 46.4, "Mississippi": 32.3,
    "Missouri": 38.6, "Montana": 46.8, "Nebraska": 41.1, "Nevada": 38.8,
    "New Hampshire": 43.2, "New Jersey": 40.1, "New Mexico": 34.5, "New York": 43.0,
    "North Carolina": 35.6, "North Dakota": 47.5, "Ohio": 40.4, "Oklahoma": 35.0,
    "Oregon": 43.8, "Pennsylvania": 41.2, "Rhode Island": 41.6, "South Carolina": 34.0,
    "South Dakota": 43.9, "Tennessee": 35.5, "Texas": 31.0, "Utah": 39.3,
    "Vermont": 44.0, "Virginia": 37.4, "Washington": 47.7, "West Virginia": 38.6,
    "Wisconsin": 43.8, "Wyoming": 43.0, "District of Columbia": 38.9,
    "Puerto Rico": 18.2, "U.S. Virgin Islands": 18.3, "Guam": 13.4,
    "American Samoa": -14.3, "Northern Mariana Islands": 15.2,
}

def load_flight_data(filepath, nrows=None):
    """Load BTS flight data CSV and return cleaned DataFrame.

    Parameters
    ----------
    filepath : str
        Path to flight_data_2024.csv or flight_data_2024_sample.csv.
    nrows : int, optional
        Limit rows (for testing).

    Returns
    -------
    pd.DataFrame with standardized columns.
    """
    usecols = [
        "month", "op_unique_carrier", "origin", "origin_city_name", "origin_state_nm",
        "dest", "dest_city_name", "dest_state_nm", "dep_delay", "arr_delay",
        "cancelled", "distance", "weather_delay", "nas_delay",
        "carrier_delay", "late_aircraft_delay", "security_delay",
    ]
    dtype = {
        "op_unique_carrier": str, "origin": str, "dest": str,
        "origin_city_name": str, "dest_city_name": str,
        "origin_state_nm": str, "dest_state_nm": str,
        "cancelled": float,
    }
    df = pd.read_csv(filepath, usecols=usecols, dtype=dtype, nrows=nrows,
                     na_values=["", " "], low_memory=False)

    df["origin"] = df["origin"].str.strip().str.upper()
    df["dest"] = df["dest"].str.strip().str.upper()
    df["op_unique_carrier"] = df["op_unique_carrier"].str.strip().str.upper()

    df = df[df["origin"] != df["dest"]]

    delay_cols = ["dep_delay", "arr_delay", "weather_delay", "nas_delay",
                  "carrier_delay", "late_aircraft_delay", "security_delay"]
    for col in delay_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    df["cancelled"] = pd.to_numeric(df["cancelled"], errors="coerce").fillna(0.0)

    print(f"[load_data] Loaded {len(df):,} flights")
    return df

def derive_airports(flights_df):
    """Derive airports DataFrame from flight data.

    Returns
    -------
    pd.DataFrame with columns: iata, name, city, country, state, latitude, longitude
    """
    origins = flights_df[["origin", "origin_city_name", "origin_state_nm"]].rename(
        columns={"origin": "iata", "origin_city_name": "city_name", "origin_state_nm": "state"}
    ).drop_duplicates(subset="iata")

    dests = flights_df[["dest", "dest_city_name", "dest_state_nm"]].rename(
        columns={"dest": "iata", "dest_city_name": "city_name", "dest_state_nm": "state"}
    ).drop_duplicates(subset="iata")

    airports = pd.concat([origins, dests]).drop_duplicates(subset="iata").reset_index(drop=True)

    airports["city"] = airports["city_name"].str.split(",").str[0].str.strip()
    airports["name"] = airports["iata"] + " Airport"
    airports["country"] = "US"

    airports["latitude"] = airports.apply(
        lambda r: AIRPORT_COORDS.get(r["iata"], (STATE_LAT.get(r["state"], 40.0), -95.0))[0],
        axis=1,
    )
    airports["longitude"] = airports.apply(
        lambda r: AIRPORT_COORDS.get(r["iata"], (40.0, -95.0))[1],
        axis=1,
    )

    airports = airports[["iata", "name", "city", "country", "state", "latitude", "longitude"]]
    return airports

def load_airport_coords(filepath):
    """Load airport coordinates from OpenFlights/Global Air Transportation Network CSV.

    Used to enrich airport lat/lon beyond the hardcoded lookup.

    Parameters
    ----------
    filepath : str
        Path to airports.csv (OpenFlights format, no header).

    Returns
    -------
    dict : {IATA_code: (latitude, longitude)}
    """
    cols = ["airport_id", "name", "city", "country", "iata", "icao",
            "latitude", "longitude", "altitude", "timezone", "dst", "tz_db", "type", "source"]
    try:
        df = pd.read_csv(filepath, header=None, names=cols, na_values=["\\N", ""])
        df["iata"] = df["iata"].astype(str).str.strip().str.upper()
        df = df[df["iata"].str.match(r"^[A-Z]{3}$", na=False)]
        df = df.drop_duplicates(subset="iata", keep="first")
        coords = dict(zip(df["iata"], zip(df["latitude"], df["longitude"])))
        print(f"[load_data] Loaded coordinates for {len(coords)} airports from {filepath}")
        return coords
    except Exception as e:
        print(f"[load_data] Could not load airport coords: {e}")
        return {}

def compute_delay_stats(flights_df):
    """Compute historical delay statistics per airport, route, and month.

    Returns
    -------
    dict with keys:
        airport_stats : pd.DataFrame — per-airport delay statistics
        route_stats : pd.DataFrame — per-route delay statistics
        monthly_stats : pd.DataFrame — per-month global statistics
        airport_month_stats : pd.DataFrame — per-airport-month statistics
    """
    airport_origin = flights_df.groupby("origin").agg(
        total_flights=("dep_delay", "count"),
        avg_dep_delay=("dep_delay", "mean"),
        avg_arr_delay=("arr_delay", "mean"),
        avg_weather_delay=("weather_delay", "mean"),
        avg_nas_delay=("nas_delay", "mean"),
        avg_carrier_delay=("carrier_delay", "mean"),
        avg_late_aircraft_delay=("late_aircraft_delay", "mean"),
        cancel_rate=("cancelled", "mean"),
        pct_delayed=("dep_delay", lambda x: (x > 15).mean()),
    ).reset_index().rename(columns={"origin": "iata"})

    airport_dest = flights_df.groupby("dest").agg(
        total_flights_dest=("arr_delay", "count"),
        avg_arr_delay_dest=("arr_delay", "mean"),
    ).reset_index().rename(columns={"dest": "iata"})

    airport_stats = airport_origin.merge(airport_dest, on="iata", how="outer")
    airport_stats["total_flights"] = airport_stats["total_flights"].fillna(0) + airport_stats["total_flights_dest"].fillna(0)

    airport_stats["delay_score_raw"] = (
        0.30 * airport_stats["avg_dep_delay"].fillna(0).clip(lower=0)
        + 0.20 * airport_stats["avg_weather_delay"].fillna(0)
        + 0.25 * airport_stats["avg_nas_delay"].fillna(0)
        + 0.15 * airport_stats["avg_late_aircraft_delay"].fillna(0)
        + 0.10 * airport_stats["cancel_rate"].fillna(0) * 100
    )

    dmin, dmax = airport_stats["delay_score_raw"].min(), airport_stats["delay_score_raw"].max()
    if dmax > dmin:
        airport_stats["delay_score"] = (airport_stats["delay_score_raw"] - dmin) / (dmax - dmin)
    else:
        airport_stats["delay_score"] = 0.5
    airport_stats = airport_stats.set_index("iata")

    route_stats = flights_df.groupby(["origin", "dest"]).agg(
        flight_count=("dep_delay", "count"),
        avg_dep_delay=("dep_delay", "mean"),
        avg_arr_delay=("arr_delay", "mean"),
        avg_weather_delay=("weather_delay", "mean"),
        avg_nas_delay=("nas_delay", "mean"),
        avg_late_aircraft=("late_aircraft_delay", "mean"),
        cancel_rate=("cancelled", "mean"),
        pct_delayed=("dep_delay", lambda x: (x > 15).mean()),
        avg_distance=("distance", "mean"),
    ).reset_index()

    route_stats["route_delay_score_raw"] = (
        0.30 * route_stats["avg_dep_delay"].clip(lower=0)
        + 0.20 * route_stats["avg_weather_delay"]
        + 0.25 * route_stats["avg_nas_delay"]
        + 0.15 * route_stats["avg_late_aircraft"]
        + 0.10 * route_stats["cancel_rate"] * 100
    )
    rmin, rmax = route_stats["route_delay_score_raw"].min(), route_stats["route_delay_score_raw"].max()
    if rmax > rmin:
        route_stats["route_delay_score"] = (route_stats["route_delay_score_raw"] - rmin) / (rmax - rmin)
    else:
        route_stats["route_delay_score"] = 0.5

    monthly_stats = flights_df.groupby("month").agg(
        flight_count=("dep_delay", "count"),
        avg_dep_delay=("dep_delay", "mean"),
        avg_weather_delay=("weather_delay", "mean"),
        avg_nas_delay=("nas_delay", "mean"),
        cancel_rate=("cancelled", "mean"),
        pct_delayed=("dep_delay", lambda x: (x > 15).mean()),
    ).reset_index()

    airport_month = flights_df.groupby(["origin", "month"]).agg(
        flight_count=("dep_delay", "count"),
        avg_dep_delay=("dep_delay", "mean"),
        avg_weather_delay=("weather_delay", "mean"),
        cancel_rate=("cancelled", "mean"),
        pct_delayed=("dep_delay", lambda x: (x > 15).mean()),
    ).reset_index().rename(columns={"origin": "iata"})

    print(f"[load_data] Delay stats: {len(airport_stats)} airports, {len(route_stats)} routes")

    return {
        "airport_stats": airport_stats,
        "route_stats": route_stats,
        "monthly_stats": monthly_stats,
        "airport_month_stats": airport_month,
    }

def derive_routes(flights_df):
    """Derive routes DataFrame with carrier info from flight data.

    Returns
    -------
    pd.DataFrame with columns: src_airport, dst_airport, airline, flight_count
    """
    routes = flights_df.groupby(["origin", "dest", "op_unique_carrier"]).size().reset_index(name="flight_count")
    routes = routes.rename(columns={
        "origin": "src_airport",
        "dest": "dst_airport",
        "op_unique_carrier": "airline",
    })
    return routes

def derive_airlines(flights_df):
    """Derive airlines DataFrame from flight data.

    Returns
    -------
    pd.DataFrame with columns: iata, name, flight_count
    """
    airlines = flights_df.groupby("op_unique_carrier").size().reset_index(name="flight_count")
    airlines = airlines.rename(columns={"op_unique_carrier": "iata"})
    airlines["name"] = airlines["iata"]
    airlines = airlines.sort_values("flight_count", ascending=False).reset_index(drop=True)
    return airlines

def generate_synthetic_data(n_airports=200, n_routes=1500, n_airlines=30, seed=42):
    """Generate synthetic aviation network data for demo purposes."""
    rng = np.random.RandomState(seed)
    hub_codes = ["ATL", "ORD", "DFW", "DEN", "LAX", "JFK", "SFO", "SEA", "MIA", "LHR",
                 "CDG", "FRA", "AMS", "DXB", "SIN", "HKG", "NRT", "PEK", "ICN", "SYD"]
    other_codes = []
    while len(other_codes) < n_airports - len(hub_codes):
        code = "".join(rng.choice(list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"), 3))
        if code not in hub_codes and code not in other_codes:
            other_codes.append(code)
    all_codes = hub_codes + other_codes
    all_codes = all_codes[:n_airports]
    airports_df = pd.DataFrame({
        "iata": all_codes,
        "name": [f"Airport_{c}" for c in all_codes],
        "city": [f"City_{c}" for c in all_codes],
        "country": ["Synthetic"] * n_airports,
        "state": ["Unknown"] * n_airports,
        "latitude": rng.uniform(-60, 70, n_airports),
        "longitude": rng.uniform(-180, 180, n_airports),
    })
    airline_codes = []
    while len(airline_codes) < n_airlines:
        code = "".join(rng.choice(list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"), 2))
        if code not in airline_codes:
            airline_codes.append(code)
    airlines_df = pd.DataFrame({
        "iata": airline_codes,
        "name": [f"Airline_{c}" for c in airline_codes],
        "flight_count": rng.randint(10, 500, n_airlines),
    })
    routes = set()
    while len(routes) < n_routes:
        if rng.random() < 0.6:
            src = rng.choice(hub_codes[:min(len(hub_codes), n_airports)])
        else:
            src = all_codes[rng.randint(0, n_airports)]
        dst = all_codes[rng.randint(0, n_airports)]
        if src != dst:
            airline = airline_codes[rng.randint(0, n_airlines)]
            routes.add((airline, src, dst))
    routes_df = pd.DataFrame(list(routes), columns=["airline", "src_airport", "dst_airport"])
    routes_df["flight_count"] = rng.randint(1, 100, len(routes_df))
    return airports_df, routes_df, airlines_df

def load_all(data_dir):
    """Load all data. Prefers real flight data, falls back to synthetic.

    Parameters
    ----------
    data_dir : str
        Path to directory containing CSV files.

    Returns
    -------
    dict with keys: airports, routes, airlines, delay_stats, flights_df, synthetic
    """
    flight_path = _find_file(data_dir, [
        "flight_data_2024.csv", "flight_data_2024_sample.csv",
        "flights_sample_3m.csv",
    ])
    airport_coords_path = _find_file(data_dir, ["airports.csv", "airports.dat"])

    if flight_path:
        print(f"[load_data] Loading flight data from {os.path.basename(flight_path)}...")
        flights_df = load_flight_data(flight_path)

        extra_coords = {}
        if airport_coords_path:
            extra_coords = load_airport_coords(airport_coords_path)
            AIRPORT_COORDS.update(extra_coords)

        airports = derive_airports(flights_df)
        routes = derive_routes(flights_df)
        airlines = derive_airlines(flights_df)
        delay_stats = compute_delay_stats(flights_df)

        if extra_coords:
            airports["latitude"] = airports["iata"].map(
                lambda x: AIRPORT_COORDS.get(x, (airports.loc[airports["iata"] == x, "latitude"].iloc[0] if len(airports[airports["iata"] == x]) > 0 else 40.0, 0))[0]
            )
            airports["longitude"] = airports["iata"].map(
                lambda x: AIRPORT_COORDS.get(x, (0, airports.loc[airports["iata"] == x, "longitude"].iloc[0] if len(airports[airports["iata"] == x]) > 0 else -95.0))[1]
            )

        print(f"[load_data] Final: {len(airports)} airports, {len(routes)} route-carrier pairs, "
              f"{airlines['flight_count'].sum():,} total flights")

        return {
            "airports": airports,
            "routes": routes,
            "airlines": airlines,
            "delay_stats": delay_stats,
            "flights_df": flights_df,
            "synthetic": False,
        }
    else:
        print("[load_data] No flight data found — generating synthetic data")
        airports, routes, airlines = generate_synthetic_data()
        return {
            "airports": airports,
            "routes": routes,
            "airlines": airlines,
            "delay_stats": None,
            "flights_df": None,
            "synthetic": True,
        }

def _find_file(directory, candidates):
    """Return the first file in directory matching one of the candidate names."""
    for name in candidates:
        path = os.path.join(directory, name)
        if os.path.isfile(path):
            return path
    return None
