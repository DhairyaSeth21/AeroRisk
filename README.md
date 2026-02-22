# AeroRisk — Network-Aware, ML-Driven B2B Travel Insurance Pricing Engine

AeroRisk is a full-stack system that models the US aviation network as a graph, trains ML models on 7M+ real flight records, integrates historical weather data, and applies actuarial science to compute fair, route-specific travel insurance premiums — replacing the flat-rate pricing used by the industry today.

---

## The Problem

Travel insurance is priced with a flat rate. A $12 policy covers Chicago O'Hare → Denver in January the same as Phoenix → San Diego in October. This ignores:

- **Network effects** — hub airports amplify delays through cascading disruptions
- **Route-specific history** — some routes are structurally more delay-prone than others
- **Seasonal weather patterns** — not just at the airports, but along the entire flight path
- **Carrier reliability** — mechanical and operational delay patterns vary by airline

AeroRisk prices each trip individually based on the actual risk.

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Data Processing** | Python, Pandas, NumPy | Ingest and clean 7M+ BTS flight records |
| **Network Analysis** | NetworkX | Build aviation graph, compute degree/betweenness/PageRank centrality |
| **Machine Learning** | scikit-learn (GradientBoosting) | Predict severe delays (>3hr), cancellations, expected delay minutes |
| **Weather Data** | Open-Meteo Archive API | Historical monthly weather at origin, destination, and en-route waypoints |
| **Ticket Pricing** | Amadeus Flight Offers Search API | Live economy fare lookups (with distance-based fallback) |
| **Actuarial Engine** | Pure Python (math) | Frequency × severity pricing with LAE, risk load, catastrophe load, reinsurance |
| **Backend API** | FastAPI + Uvicorn | Async REST API with CORS, lifespan pipeline loading |
| **Dashboard** | Streamlit + Plotly | 3-page interactive dashboard (quotes, what-if simulator, systemic risk) |
| **Frontend** | Next.js 16, React 19, TypeScript 5 | Production landing page, quote tool, simulator, dashboard |
| **Styling** | Tailwind CSS 4 | Responsive dark-mode UI |
| **Charts** | Recharts 3.7, Plotly Express | Interactive visualizations (gauges, scatter plots, radar charts, bar charts) |
| **Serialization** | Pickle | ML model persistence with version control (auto-retrain on feature changes) |

---

## Data Sources

| Source | Description | Size |
|--------|-------------|------|
| **Bureau of Transportation Statistics (BTS)** | US domestic flight records for 2024 — departure/arrival delays, cancellations, weather/NAS/carrier/late-aircraft delay breakdowns | 7M+ rows |
| **Open-Meteo Archive API** | Historical daily weather for any lat/lon — temperature, precipitation, snowfall, wind speed/gusts, WMO severe weather codes | Per-request |
| **Amadeus Flight Offers Search API** | Live economy one-way ticket prices from GDS | Per-request |
| **OpenFlights** | Airport coordinates (IATA code, latitude, longitude) | 100+ US airports |
| **FAA (heuristic)** | Airport weather vulnerability multipliers (e.g., ORD: 1.45×, DEN: 1.35×, SFO: 1.25×) | Hardcoded from historical disruption data |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INTERFACES                          │
│  Next.js Frontend (port 3000)  │  Streamlit Dashboard (8501)   │
└──────────────┬─────────────────┴──────────────┬─────────────────┘
               │ REST API calls                 │ Direct Python calls
               ▼                                ▼
┌──────────────────────────┐     ┌──────────────────────────────┐
│   FastAPI Backend (8000) │     │     Streamlit app.py         │
│   api/main.py            │     │     (loads pipeline once,    │
│   api/routes/            │     │      caches in session)      │
│     quote.py             │     └──────────────┬───────────────┘
│     simulate.py          │                    │
│     dashboard.py         │                    │
│     airports.py          │                    │
└──────────┬───────────────┘                    │
           │                                    │
           ▼                                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                     PIPELINE (api/pipeline.py)                  │
│  Loads once at startup: data → graph → metrics → ML → risk     │
└──────────┬──────────────────────────────────────────────────────┘
           │
           ▼
┌─────────────────────────────────────────────────────────────────┐
│                        CORE ENGINE (src/)                       │
│                                                                 │
│  load_data.py ──► build_graph.py ──► metrics.py                │
│       │                                   │                     │
│       ▼                                   ▼                     │
│  delay_stats          risk_model.py ◄── airport_risk            │
│       │                    │                                    │
│       ▼                    ▼                                    │
│  ml_model.py ──────► quote.py ◄──── pricing.py                 │
│       │                    │              │                     │
│       │                    │              ▼                     │
│       │                    │        actuarial_premium            │
│       ▼                    ▼                                    │
│  predict_disruption   explain_trip_quote()                      │
│                            │                                    │
│  weather_api.py ───────────┘                                    │
│  ticket_price_api.py ──────┘                                    │
│  simulator.py (what-if scenarios)                               │
└─────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
airorisk/
├── data/
│   ├── raw/
│   │   ├── flight_data_2024.csv       # 7M+ BTS flight records
│   │   └── airports.csv               # OpenFlights coordinates (optional)
│   ├── models/
│   │   └── disruption_models.pkl      # Cached GradientBoosting models (v4)
│   └── processed/                     # Reserved for cached outputs
├── src/
│   ├── load_data.py                   # Data ingestion, cleaning, delay statistics
│   ├── build_graph.py                 # NetworkX graph construction
│   ├── metrics.py                     # Centrality metrics (degree, betweenness, PageRank)
│   ├── risk_model.py                  # 5-component trip risk scoring
│   ├── ml_model.py                    # GradientBoosting training & prediction (3 models)
│   ├── pricing.py                     # Actuarial premium calculation
│   ├── quote.py                       # Single-call trip quote with full audit trail
│   ├── simulator.py                   # Hub outage, congestion spike, weather shift scenarios
│   ├── weather_api.py                 # Open-Meteo historical weather + en-route waypoints
│   └── ticket_price_api.py            # Amadeus live ticket price lookup
├── api/
│   ├── main.py                        # FastAPI app with CORS + lifespan loading
│   ├── pipeline.py                    # Module-level state (graph, models, risk data)
│   └── routes/
│       ├── airports.py                # GET /api/airports
│       ├── quote.py                   # POST /api/quote
│       ├── simulate.py                # POST /api/simulate
│       └── dashboard.py               # GET /api/dashboard, GET /api/airport/{code}
├── frontend/
│   ├── app/
│   │   ├── layout.tsx                 # Root layout (dark mode, Inter font)
│   │   ├── page.tsx                   # Landing page (hero, pipeline viz, stats)
│   │   ├── quote/page.tsx             # Quote tool (gauge, risk bars, payouts)
│   │   ├── simulate/page.tsx          # What-if simulator (sliders, before/after)
│   │   └── dashboard/page.tsx         # Systemic risk dashboard (scatter, radar, histo)
│   ├── lib/
│   │   ├── api.ts                     # API client (fetch functions)
│   │   ├── types.ts                   # TypeScript interfaces (30+ fields)
│   │   └── constants.ts               # UI labels, colors, risk color helpers
│   ├── package.json                   # Next.js 16, React 19, Recharts, Tailwind
│   └── tsconfig.json                  # TypeScript config
├── tests/
│   ├── test_api.py                    # FastAPI contract tests (frozen golden values)
│   └── test_golden.py                 # Full pipeline golden tests
├── .streamlit/
│   └── config.toml                    # Streamlit dark theme config
├── app.py                             # Streamlit dashboard (3 pages)
├── main.py                            # CLI demo runner (full pipeline)
└── README.md
```

---

## End-to-End Pipeline

### Step 1 — Data Loading (`src/load_data.py`)

Loads 7M+ BTS flight records and computes four levels of delay statistics:

| Stat Level | Granularity | Metrics Computed |
|------------|-------------|-----------------|
| **Per-airport** | Each of 348+ airports | avg departure/arrival/weather/NAS/carrier/late-aircraft delay, cancel rate, delay score |
| **Per-route** | Each origin-destination pair | Same metrics scoped to the specific route |
| **Per-month** | Global monthly averages | Seasonal delay baselines (Jan–Dec) |
| **Per-airport-month** | Airport × month | Seasonal profiles per airport |

The **delay score** is a composite:

```
delay_score = 0.30 × avg_dep_delay
            + 0.20 × avg_weather_delay
            + 0.25 × avg_nas_delay
            + 0.15 × avg_late_aircraft_delay
            + 0.10 × (cancel_rate × 100)
→ normalized to [0, 1]
```

Functions:
- `load_flight_data(filepath, nrows)` — Loads BTS CSV, standardizes IATA codes, removes self-loops, fills NaN delays with 0
- `derive_airports(flights_df)` — Extracts unique airports with city/state metadata
- `load_airport_coords(filepath)` — Enriches airports with lat/lon from OpenFlights (fallback: hardcoded coordinates for 100+ US airports, then state centroids)
- `compute_delay_stats(flights_df)` — Computes all four stat levels
- `derive_routes(flights_df)` — Extracts route-carrier pairs with flight counts
- `derive_airlines(flights_df)` — Extracts per-airline statistics
- `generate_synthetic_data()` — Fallback synthetic network if no CSV is present
- `load_all(data_dir)` — High-level orchestrator (tries real data first, falls back to synthetic)

### Step 2 — Graph Construction (`src/build_graph.py`)

Builds an undirected NetworkX graph of the US aviation network:

- **Nodes**: Airports (keyed by IATA code)
  - Attributes: name, city, country, state, latitude, longitude
- **Edges**: Routes between airports (A→B and B→A collapsed into one undirected edge)
  - Attributes: airlines (set of carriers), flight_count (total flights on route)

Functions:
- `build_aviation_graph(airports_df, routes_df)` — Constructs the graph
- `get_graph_summary(G)` — Returns node count, edge count, density, max degree

### Step 3 — Network Centrality (`src/metrics.py`)

Computes three centrality metrics for every airport, all normalized to [0, 1]:

| Metric | What It Measures | Why It Matters |
|--------|-----------------|----------------|
| **Degree Centrality** | Direct connections (routes) | Raw connectivity — how many airports you can reach |
| **Betweenness Centrality** | Fraction of shortest paths that pass through this airport | Structural bottleneck — if this airport breaks, how many connections are severed |
| **PageRank** | Recursive network influence (Google's algorithm) | Importance beyond direct connections — connected to important airports |

Optimization: For graphs with >500 nodes, betweenness centrality uses **sampling approximation** (k=200 random nodes) to avoid O(n³) exact computation.

Functions:
- `compute_degree_centrality(G)` → dict
- `compute_betweenness_centrality(G)` → dict (exact or approximate)
- `compute_pagerank(G)` → dict
- `normalize_dict(d)` → min-max normalization to [0, 1]
- `compute_all_metrics(G)` → DataFrame indexed by IATA with 3 columns

### Step 4 — Risk Model (`src/risk_model.py`)

Computes trip risk as a weighted combination of 5 independent components:

**Airport Risk** (base layer):
```
AirportRisk = 0.50 × betweenness + 0.30 × degree + 0.20 × pagerank
```

**5-Component Trip Risk** (when historical delay data is available):

| Component | Weight | Calculation |
|-----------|--------|-------------|
| **Historical Delay** | 40% | 0.40 × route_delay_score + 0.40 × avg(airport_scores) + 0.20 × monthly_adjustment |
| **Route Congestion** | 20% | Endpoint risk + airline density boost (min(num_airlines/20, 1) × 0.3) |
| **Airport Traffic** | 15% | 0.50 × origin_risk + 0.50 × dest_risk |
| **Weather** | 15% | Live API data (preferred) or heuristic: 0.60 × season_risk + 0.40 × region_risk |
| **Mechanical/Ops** | 10% | (carrier_delay + late_aircraft_delay) / 30, capped at 1.0 |

The weather component includes **airport-specific vulnerability multipliers** derived from FAA disruption data (e.g., ORD: 1.45×, DEN: 1.35×, SFO: 1.25×, LAX: 1.05×).

Functions:
- `compute_airport_risk(metrics_df, weights)` — Centrality-weighted airport risk
- `compute_route_risk(G, airport_risk)` — Risk per route (weighted average of endpoints)
- `compute_airline_exposure(route_risk_df)` — Total risk exposure per airline
- `weather_risk_proxy(origin_lat, dest_lat, month, season)` — Heuristic weather risk
- `historical_delay_risk(origin, destination, delay_stats, month)` — Delay-based risk
- `mechanical_risk(origin, destination, delay_stats)` — Carrier/operational risk
- `compute_trip_risk(...)` — Full 5-component composite (returns score + component breakdown)

### Step 5 — ML Disruption Prediction (`src/ml_model.py`)

Three Gradient Boosting models trained on 500K sampled flights with **23 engineered features**:

**Feature Engineering (23 features):**

| Group | Count | Features |
|-------|-------|----------|
| Origin airport stats | 9 | avg_dep_delay, avg_weather_delay, avg_nas_delay, avg_carrier_delay, cancel_rate, delay_score, degree_centrality, betweenness_centrality, pagerank |
| Destination airport stats | 9 | Same 9 features for destination |
| Temporal | 2 | month_sin = sin(2π × month/12), month_cos = cos(2π × month/12) — cyclical encoding so Jan is near Dec |
| Route | 1 | Distance (miles) |
| Dynamic: weather | 1 | weather_risk — seasonal baseline (adjustable for what-if scenarios) |
| Dynamic: congestion | 1 | congestion_risk — 40% structural centrality + 40% monthly NAS delay + 20% noise |

**Three Models:**

| Model | Type | Target | Hyperparameters |
|-------|------|--------|-----------------|
| Severe Delay Classifier | GradientBoostingClassifier | P(departure delay > 180 min) | n_estimators=200, max_depth=5, lr=0.1, subsample=0.8 |
| Cancellation Classifier | GradientBoostingClassifier | P(cancelled) | Same |
| Delay Regressor | GradientBoostingRegressor | Expected delay in minutes (clipped 0–600) | Same |

**Evaluation Metrics:**
- Classifiers: ROC-AUC, Precision-Recall AUC, Brier Score
- Regressor: R² Score

**Key Design Decision — Dynamic Features for What-If Scenarios:**
The `weather_risk` and `congestion_risk` features are **model inputs**, not outputs. When a user runs a simulation (e.g., "congestion spike at ORD"), we change these input features and let the model — trained on 7M real flights — predict the outcome. No hand-tuned multipliers.

**Model Persistence:**
- Saved to `data/models/disruption_models.pkl` via pickle
- `MODEL_VERSION = 4` — version mismatch triggers automatic retraining
- Cached in memory during API/dashboard uptime

Functions:
- `build_training_features(flights_df, delay_stats, metrics_df)` — Constructs 23-feature matrix from 500K sampled flights
- `train_models(X, y_severe, y_cancel, y_delay_min)` — Trains all 3 models, prints evaluation metrics
- `save_models(ml_models)` — Persists to disk with version tag
- `load_models()` — Loads cached models (retrains if version mismatch)
- `predict_disruption(ml_models, origin, destination, month, ...)` — Returns P(severe), P(cancel), expected_delay_min

### Step 6 — Weather Integration (`src/weather_api.py`)

Fetches historical weather data from Open-Meteo Archive API (free, no API key required):

**Data Fetched (daily, aggregated to monthly):**
- Temperature: max/min
- Precipitation: total mm, days with >1mm
- Snowfall: total cm, days with >0.5cm
- Wind: max speed, max gusts, average max
- Freezing days: min temp ≤ 0°C
- Severe weather days: WMO codes for heavy rain, freezing rain, heavy snow, thunderstorms

**Weather Risk Score (composite, 0–1):**

| Sub-Component | Weight | Threshold |
|---------------|--------|-----------|
| Severe weather days | 30% | 20% of days in month = max risk |
| Snow/ice risk | 25% | 50cm+ snowfall or all days freezing = max risk |
| Wind risk | 20% | Avg >25 km/h or gusts >50 km/h triggers risk |
| Precipitation days | 15% | 50%+ rainy days = max risk |
| Temperature extremes | 10% | Below −10°C or above 40°C triggers risk |

**En-Route Weather (the differentiator):**
Most systems only check weather at origin and destination. AeroRisk computes the **great-circle flight path** using spherical linear interpolation (slerp), samples 3 waypoints along the route, fetches weather for each, and combines:

```
en_route_risk = 0.40 × avg(origin, destination) + 0.60 × worst(waypoints)
```

A BOS→SEA flight crosses the Great Lakes, Northern Plains, and Cascades — we know that.

Functions:
- `fetch_monthly_weather(lat, lon, month, year)` — Calls Open-Meteo Archive API
- `compute_weather_risk(monthly_data)` — Composite risk from 5 sub-components
- `get_trip_weather(G, origin, destination, month)` — Full trip weather with en-route waypoints (slerp interpolation)

### Step 7 — Actuarial Premium Pricing (`src/pricing.py`)

Converts risk predictions into a real insurance premium using actuarial principles:

**Gross Premium Formula:**
```
GrossPremium = (E[Loss] + LAE + RiskLoad + CatLoad + Reinsurance) / (1 − ExpenseRatio − ProfitMargin)
```

**Step-by-step:**

1. **Claim Frequency** — P(claimable event: severe delay >3hrs OR cancellation)
   - Base rates: 4% severe delay, 2% cancellation (national averages)
   - Weather adjustment: scales up with weather risk (up to 2.6× for extreme weather)
   - Congestion adjustment: 1 + 0.3 × congestion_risk
   - Weather-hub interaction: `exp(0.5 × storm_risk × hub_index)` — non-linear amplification at major hubs
   - **ML override**: When ML models are available, predicted probabilities replace formula estimates

2. **Claim Severity** — Expected payout per claim event
   - Delay 3–6 hours: $50 (meals/incidentals)
   - Overnight delay: +$150 hotel (probability 25–45% based on average delay severity)
   - Cancellation: rebooking cost differential (25–60% of ticket price, based on congestion)
   - Capped at $300 rebooking differential

3. **Expected Loss** — P(claim) × E[payout], adjusted by:
   - Centrality multiplier: `1.0 + 0.15 × avg_betweenness + 0.10 × avg_degree`
   - Mechanical multiplier: `1.0 + 0.02 × max(avg_carrier_delay − 5, 0)` (capped at 1.30)

4. **Actuarial Loadings:**

   | Loading | Rate | Purpose |
   |---------|------|---------|
   | Loss Adjustment Expense (LAE) | 8% of loss | Claims processing and investigation |
   | Risk Load | 10% of loss | Parameter uncertainty and volatility |
   | Catastrophe Load | 5% of loss × (1 + 2 × storm_risk) | Extreme weather events |
   | Reinsurance | 3% of loss | Cost of reinsurance capacity |
   | Expense Ratio | 25% of premium | Admin, distribution, overhead |
   | Profit Margin | 10% of premium | Target underwriting profit |

5. **Final Premium:**
   ```
   premium = (adjusted_loss + LAE + risk_load + cat_load + reinsurance) / 0.65
   ```
   - Floor: $7.00 (no policy priced below subsistence cost)
   - No hard ceiling — actuarial math determines the price
   - Realistic range: $8–$75 for US domestic travel delay insurance

**Ticket Price Estimation** (when Amadeus API unavailable):

| Distance | Formula |
|----------|---------|
| ≤500 mi | $60 floor + distance × $0.20/mi |
| 500–1500 mi | $60 + (distance − 500) × $0.11/mi |
| >1500 mi | $170 + (distance − 1500) × $0.08/mi |

Adjusted by seasonal multipliers (winter: 1.15×, summer: 1.10×, spring: 0.95×, fall: 0.90×) and hub surcharge (+5–10% for high-centrality routes).

Functions:
- `estimate_ticket_price(route_distance, month, hub_centrality)` — Distance-based fare estimation
- `estimate_claim_frequency(trip_risk_result, ...)` — P(claimable event)
- `estimate_payout_scenarios(trip_result, ...)` — Itemized payout table (4 scenarios)
- `actuarial_premium(trip_result, ...)` — Full gross premium with audit trail

### Step 8 — Quote Assembly (`src/quote.py`)

`explain_trip_quote()` is the single-call function that orchestrates the entire pipeline for one trip:

```
Weather fetch → Trip risk (5 components) → ML prediction → Ticket price → Actuarial premium
```

Returns a dict with 30+ keys: trip risk score, component breakdown, ML predictions, claim probabilities, premium chain (raw → adjusted → loaded → gross → bounded), payout scenarios, weather data, and context metadata.

### Step 9 — Scenario Simulation (`src/simulator.py`)

Three simulation modes:

| Simulation | What Changes | Use Case |
|-----------|--------------|----------|
| **Hub Outage** | Removes an airport node from the graph | Measure % routes lost, network fragmentation, per-airline impact |
| **Congestion Spike** | Multiplies congestion_risk input (1.0–3.0×) at a specific airport | "What if ORD has a ground stop?" |
| **Weather Shift** | Multiplies weather risk (1.0–2.5×) | "What if a storm system moves in?" |

All scenarios use the ML model with modified input features — no hand-tuned multipliers.

Functions:
- `simulate_hub_outage(G, airport_code, route_risk_df)` — Network topology impact
- `simulate_congestion_spike(G, ..., congested_airport, multiplier, ...)` — Congestion shock
- `simulate_weather_shift(G, ..., weather_multiplier, ...)` — Weather worsening

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/airports` | Returns sorted list of 348+ valid IATA airport codes |
| POST | `/api/quote` | Full trip quote (origin, destination, month, flat_price) → risk, premium, components, ML predictions, payouts |
| POST | `/api/simulate` | What-if scenario (congestion_mult, weather_mult) → baseline vs scenario comparison |
| GET | `/api/dashboard` | Top 10 riskiest airports, top 10 riskiest routes, scatter plot data, risk distribution stats |
| GET | `/api/airport/{code}` | Single airport detail (risk, centrality, delay stats, connections) |

**Request example — POST `/api/quote`:**
```json
{
  "origin": "ORD",
  "destination": "DEN",
  "month": 1,
  "flat_price": 20.0
}
```

**Response includes:** trip_risk, components (5 values + weights), p_severe_delay, p_cancel, p_claim_final, expected_payout, fair_premium, flat_price, gap, percentile, payout_scenarios, weather data, ML impact, top 3 risk drivers.

---

## User Interfaces

### Streamlit Dashboard (`app.py`) — 3 Pages

**Page 1: Get a Quote**
- Select origin, destination, month, flat baseline price
- View: trip risk score (0–100), fair premium vs flat price gap, risk percentile (vs 1000 random trips), component breakdown (raw + weighted bar charts), payout scenarios table, full actuarial transparency

**Page 2: What-If Simulator**
- Adjust congestion severity (1.0–3.0×) and weather severity (1.0–2.5×)
- See before/after: trip risk, disruption probability, fair premium, component comparison charts

**Page 3: Systemic Risk Dashboard**
- Top 10 riskiest airports (network risk, avg delay, cancel rate)
- Top 10 riskiest routes
- Scatter: betweenness centrality vs delay (bubble = flight volume, color = cancel rate)
- Scatter: delay vs cancellation rate (color = network risk)
- Risk distribution histogram with percentile markers
- Airport explorer: select any airport → radar chart (betweenness, degree, delay, cancel rate, risk)

### Next.js Frontend (`frontend/`) — 4 Pages

**Landing Page** — Hero section, stats strip (348 airports, 3400+ routes, 7M flights, 5 components), pipeline visualization, value proposition

**Quote Page** — Speedometer gauge for trip risk, horizontal risk bars for each component, premium comparison, payout scenarios

**Simulator Page** — Toggle controls for congestion/weather, sliders for severity, baseline vs scenario cards with component comparison charts

**Dashboard Page** — Bar charts (top airports/routes), scatter plots (centrality vs delay, delay vs cancellation), risk distribution histogram, airport radar explorer

---

## Running the Project

### Prerequisites
```bash
pip install pandas networkx numpy scikit-learn streamlit fastapi uvicorn requests plotly
```

### Option 1: CLI Demo
```bash
cd airorisk
python main.py
```
Runs the full pipeline: loads 7M flights → builds graph → trains ML → quotes sample trips → runs simulations → prints leaderboards.

### Option 2: Streamlit Dashboard
```bash
cd airorisk
streamlit run app.py
```
Opens interactive 3-page dashboard on port 8501.

### Option 3: FastAPI + Next.js Frontend
```bash
# Terminal 1 — API server
cd airorisk
uvicorn api.main:app --reload

# Terminal 2 — Frontend
cd airorisk/frontend
npm install && npm run dev
```
API on port 8000, frontend on port 3000.

### Environment Variables (optional)
```bash
AMADEUS_CLIENT_ID=...        # For live ticket prices
AMADEUS_CLIENT_SECRET=...
AMADEUS_BASE_URL=https://test.api.amadeus.com  # Default: test environment
```

### Data Setup
Place `flight_data_2024.csv` (BTS) in `data/raw/`. If absent, the system falls back to synthetic data generation.

---

## Key Design Decisions

1. **Betweenness centrality weighted at 50%** — An airport that lies on many shortest paths is a structural chokepoint. When it fails, cascading disruptions propagate through the network. This is the single most important predictor of systemic risk.

2. **Weather-hub exponential interaction** — `exp(0.5 × storm_risk × hub_index)`: a storm at a small regional airport has linear impact; a storm at O'Hare has exponential impact. Same weather, different network position, radically different consequence.

3. **ML features are model inputs, not outputs** — `weather_risk` and `congestion_risk` are input features to the Gradient Boosting models. What-if scenarios modify these inputs and let the model (trained on 7M flights) predict the outcome. The model has seen what congestion spikes do to real flights.

4. **Cyclical month encoding** — `sin(2π·month/12)` and `cos(2π·month/12)` ensure January is mathematically close to December, capturing the continuity of seasonal patterns.

5. **Claim threshold: >3 hours, not DOT's >15 minutes** — Travel insurance only covers substantial disruption. ~20% of DOT-delayed flights (>15 min) are severely delayed (>3 hrs). This distinction is actuarially meaningful.

6. **En-route weather via spherical interpolation** — 3 waypoints sampled along the great-circle path using slerp. Combined risk: 40% endpoint average + 60% worst en-route point. En-route dominates because you can't avoid flying through weather.

7. **Approximate betweenness for scalability** — Exact betweenness is O(n³). For >500 nodes, we sample k=200 nodes for ~20% speedup with minimal accuracy loss.

8. **Frozen quote interface for golden testing** — `explain_trip_quote()` returns a fixed-schema dict. Tests assert exact values (e.g., JFK→LAX Jan: TripRisk ≈ 0.2529, premium ≈ $11.31). Any pipeline change that shifts these values is caught immediately.

---

## Tests

| Test File | What It Validates |
|-----------|------------------|
| `tests/test_api.py` | FastAPI contract tests — airports endpoint returns 300+ airports, JFK→LAX January matches frozen golden values (TripRisk, probabilities, premium), same origin/destination returns 400 |
| `tests/test_golden.py` | Full pipeline golden test — loads all data, builds graph, trains ML, computes JFK→LAX January quote, asserts all components match expected values |

---

## Assumptions

- Insurance values are **synthetic proxies** — not real contract terms
- Graph is **undirected** — route A→B treated the same as B→A
- Betweenness uses **sampling approximation** for graphs with >500 nodes
- Risk weights are tunable defaults validated against BTS delay distributions
- Premium floor of $7.00 is universal
- Airport weather vulnerability multipliers are FAA-heuristic (not ML-fitted)
- The 40% weight on historical delay reflects the finding that past performance is the strongest single predictor of future disruption

---

## What Makes This Non-Trivial

- **Network science + ML + actuarial pricing** in a single pipeline — three disciplines that rarely appear together
- **23 engineered features** including graph centrality metrics as ML inputs — the model learns that network position affects disruption probability
- **En-route weather sampling** via spherical interpolation — not just origin/destination
- **Exponential weather-hub interaction** — captures the non-linear amplification of weather events at structurally critical airports
- **ML-driven what-if scenarios** — simulations use the trained model with modified inputs, not hand-tuned multipliers
- **Full actuarial stack** — frequency × severity with LAE, risk loading, catastrophe loading, reinsurance, expense ratio, and profit margin
- **Dual interface** — both a Streamlit dashboard for demo/exploration and a production-grade FastAPI + Next.js stack
- **Golden regression tests** — frozen expected values ensure pipeline integrity across changes
