import { QuoteResponse, SimulateResponse, DashboardResponse, AirportDetail } from "./types";

export async function fetchAirports(): Promise<string[]> {
  const res = await fetch("/api/airports");
  if (!res.ok) throw new Error("Failed to fetch airports");
  const data = await res.json();
  return data.airports;
}

export async function fetchQuote(
  origin: string,
  destination: string,
  month: number,
  flat_price: number = 20.0
): Promise<QuoteResponse> {
  const res = await fetch("/api/quote", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ origin, destination, month, flat_price }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to fetch quote");
  }
  return res.json();
}

export async function fetchSimulation(
  origin: string,
  destination: string,
  month: number,
  congestion_mult?: number,
  weather_mult?: number,
): Promise<SimulateResponse> {
  const res = await fetch("/api/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ origin, destination, month, congestion_mult, weather_mult }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to run simulation");
  }
  return res.json();
}

export async function fetchDashboard(): Promise<DashboardResponse> {
  const res = await fetch("/api/dashboard");
  if (!res.ok) throw new Error("Failed to fetch dashboard");
  return res.json();
}

export async function fetchAirportDetail(code: string): Promise<AirportDetail> {
  const res = await fetch(`/api/airport/${code}`);
  if (!res.ok) throw new Error("Failed to fetch airport details");
  return res.json();
}
