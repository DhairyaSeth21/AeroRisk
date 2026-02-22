export interface QuoteResponse {
  triprisk: number;
  components: {
    airport_traffic: number;
    route_congestion: number;
    weather: number;
    historical_delay: number;
    mechanical: number;
  };
  weights: Record<string, number>;
  weather_source: string;
  weather_data: WeatherData;
  season: string;

  p_severe_delay: number;
  p_cancel: number;
  p_claim_base: number;
  weather_boost: number;
  p_claim_final: number;
  expected_delay_min: number;

  expected_payout: number;
  route_distance: number;
  expected_loss: number;
  raw_expected_loss: number;
  loadings: {
    lae: number;
    risk_load: number;
    cat_load: number;
    reinsurance: number;
  };
  adjustments: {
    centrality_multiplier: number;
    mechanical_multiplier: number;
    cat_weather_multiplier: number;
  };
  technical_premium: number;
  final_premium: number;
  bounds_applied: string;

  ticket_price: number;
  ticket_source: string;
  ticket_season: string | null;
  ticket_season_mult: number;
  premium_pct_of_ticket: number;

  payout_scenarios: {
    delay_3hr: PayoutScenario;
    delay_overnight: PayoutScenario;
    cancellation: PayoutScenario;
    cancel_overnight: PayoutScenario;
    ticket_price: number;
  };

  parameters: Record<string, number>;
  freq_source: string;
  origin: string;
  destination: string;
  month: number;

  percentile: number;
  why_drivers: string[];
  flat_price: number;
  pricing_gap: number;
  ml_impact: MlImpact | null;
}

export interface MlImpact {
  formula_p_severe: number;
  formula_p_cancel: number;
  formula_p_claim: number;
  ml_p_severe: number;
  ml_p_cancel: number;
  ml_p_claim: number;
  delta_p_claim: number;
  delta_p_severe: number;
  delta_p_cancel: number;
}

export interface PayoutScenario {
  scenario: string;
  payout: number;
  covers: string;
}

export interface WeatherData {
  origin_weather: {
    airport: string;
    risk: { risk_score: number };
    monthly: MonthlyWeather | null;
  };
  destination_weather: {
    airport: string;
    risk: { risk_score: number };
    monthly: MonthlyWeather | null;
  };
  combined_risk: number;
  live: boolean;
}

export interface MonthlyWeather {
  avg_temp: number;
  total_snowfall_cm: number;
  severe_weather_days: number;
  total_precip_mm: number;
  max_wind_kmh: number;
}

export interface SimScenarioData {
  triprisk: number;
  components: Record<string, number>;
  weights: Record<string, number>;
  p_claim_final: number;
  p_severe_delay: number;
  p_cancel: number;
  final_premium: number;
  expected_payout: number;
  expected_loss: number;
  season: string;
}

export interface SimulateResponse {
  baseline: SimScenarioData;
  scenarios: Record<string, SimScenarioData>;
}

export interface DashboardAirport {
  airport: string;
  risk: number;
  avg_delay?: number;
  cancel_pct?: number;
  flights?: number;
}

export interface DashboardRoute {
  src: string;
  dst: string;
  risk: number;
  airlines: number;
}

export interface ScatterPoint {
  airport: string;
  betweenness: number;
  degree: number;
  delay: number;
  cancel: number;
  flights: number;
  risk: number;
}

export interface DashboardResponse {
  top_airports: DashboardAirport[];
  top_routes: DashboardRoute[];
  scatter: ScatterPoint[];
  risk_stats: {
    total_airports: number;
    median: number;
    p95: number;
    max: number;
    min: number;
  };
}

export interface AirportDetail {
  airport: string;
  risk: number;
  centrality: { betweenness: number; degree: number; pagerank: number };
  delay_stats: {
    avg_dep_delay: number;
    avg_arr_delay: number;
    avg_weather_delay: number;
    avg_carrier_delay: number;
    cancel_rate: number;
    pct_delayed: number;
    total_flights: number;
  } | null;
  connections: number;
}
