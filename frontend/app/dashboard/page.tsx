"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { fetchDashboard, fetchAirportDetail, fetchQuote } from "@/lib/api";
import { DashboardResponse, AirportDetail, QuoteResponse } from "@/lib/types";
import { MONTH_NAMES } from "@/lib/constants";

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`rounded-2xl border border-gray-800 bg-gray-900 p-6 ${className}`}>
      {children}
    </div>
  );
}

function Nav() {
  return (
    <div className="flex items-center justify-between mb-6">
      <div className="flex items-center gap-5">
        <Link href="/" className="text-sm font-semibold text-gray-400 hover:text-white transition tracking-widest">AERORISK</Link>
        <Link href="/quote" className="text-xs text-gray-600 hover:text-gray-400 transition">Quote</Link>
        <Link href="/simulate" className="text-xs text-gray-600 hover:text-gray-400 transition">Simulator</Link>
        <span className="text-xs text-white font-medium">Dashboard</span>
      </div>
    </div>
  );
}

function RiskBadge({ risk }: { risk: number }) {
  const pct = risk * 100;
  const color = pct < 30 ? "text-emerald-400 bg-emerald-950/50" : pct < 60 ? "text-amber-400 bg-amber-950/50" : "text-red-400 bg-red-950/50";
  return <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${color}`}>{pct.toFixed(1)}</span>;
}

function MiniBar({ value, max, color }: { value: number; max: number; color: string }) {
  const w = Math.min((value / max) * 100, 100);
  return (
    <div className="w-20 h-1.5 bg-gray-800 rounded-full overflow-hidden">
      <div className="h-full rounded-full" style={{ width: `${w}%`, backgroundColor: color }} />
    </div>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [selectedAirport, setSelectedAirport] = useState<string>("");
  const [airportDetail, setAirportDetail] = useState<AirportDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [pricerOrigin, setPricerOrigin] = useState("");
  const [pricerDest, setPricerDest] = useState("");
  const [pricerMonth, setPricerMonth] = useState(1);
  const [pricerQuote, setPricerQuote] = useState<QuoteResponse | null>(null);
  const [pricerLoading, setPricerLoading] = useState(false);

  useEffect(() => {
    fetchDashboard()
      .then(setData)
      .catch(() => setError("Failed to load dashboard"))
      .finally(() => setLoading(false));
  }, []);

  async function loadAirport(code: string) {
    setSelectedAirport(code);
    try {
      const detail = await fetchAirportDetail(code);
      setAirportDetail(detail);
    } catch {
      setAirportDetail(null);
    }
  }

  function handleScatterClick(code: string) {
    loadAirport(code);
    if (!pricerOrigin || (pricerOrigin && pricerDest)) {
      setPricerOrigin(code);
      setPricerDest("");
      setPricerQuote(null);
    } else if (pricerOrigin && !pricerDest && code !== pricerOrigin) {
      setPricerDest(code);
      runQuickPrice(pricerOrigin, code);
    }
  }

  async function runQuickPrice(orig: string, dest: string, month?: number) {
    setPricerLoading(true);
    try {
      const q = await fetchQuote(orig, dest, month ?? pricerMonth, 20);
      setPricerQuote(q);
    } catch {
      setPricerQuote(null);
    } finally {
      setPricerLoading(false);
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-gray-500">Loading network risk data...</p>
      </div>
    );
  }
  if (error || !data) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-red-400">{error || "Failed to load"}</p>
      </div>
    );
  }

  const maxDelay = Math.max(...data.scatter.map((s) => s.delay), 1);
  const maxFlights = Math.max(...data.scatter.map((s) => s.flights), 1);

  return (
    <div className="min-h-screen px-6 lg:px-10 xl:px-16 py-6">
      <Nav />

      <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
        <Card className="py-4 text-center">
          <p className="text-2xl font-bold text-white">{data.risk_stats.total_airports}</p>
          <p className="text-xs text-gray-500">Airports</p>
        </Card>
        <Card className="py-4 text-center">
          <p className="text-2xl font-bold text-white">{(data.risk_stats.median * 100).toFixed(1)}</p>
          <p className="text-xs text-gray-500">Median Risk</p>
        </Card>
        <Card className="py-4 text-center">
          <p className="text-2xl font-bold text-amber-400">{(data.risk_stats.p95 * 100).toFixed(1)}</p>
          <p className="text-xs text-gray-500">95th Percentile</p>
        </Card>
        <Card className="py-4 text-center">
          <p className="text-2xl font-bold text-red-400">{(data.risk_stats.max * 100).toFixed(1)}</p>
          <p className="text-xs text-gray-500">Max Risk</p>
        </Card>
        <Card className="py-4 text-center">
          <p className="text-2xl font-bold text-emerald-400">{(data.risk_stats.min * 100).toFixed(1)}</p>
          <p className="text-xs text-gray-500">Min Risk</p>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

        <Card>
          <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">Top 10 riskiest airports</h3>
          <div className="grid grid-cols-6 gap-2 text-xs text-gray-600 uppercase tracking-wider pb-2 border-b border-gray-800">
            <span className="col-span-2">Airport</span>
            <span className="text-right">Risk</span>
            <span className="text-right">Avg Delay</span>
            <span className="text-right">Cancel %</span>
            <span className="text-right">Flights</span>
          </div>
          {data.top_airports.map((a, i) => (
            <div key={a.airport}
              className="grid grid-cols-6 gap-2 text-sm py-2.5 border-b border-gray-800/50 last:border-0 hover:bg-gray-800/30 cursor-pointer transition"
              onClick={() => handleScatterClick(a.airport)}>
              <span className="col-span-2 flex items-center gap-2">
                <span className="text-gray-600 text-xs w-4">{i + 1}</span>
                <span className="text-white font-medium">{a.airport}</span>
              </span>
              <span className="text-right"><RiskBadge risk={a.risk} /></span>
              <span className="text-right text-gray-400">{a.avg_delay?.toFixed(0) ?? "—"} min</span>
              <span className="text-right text-gray-400">{a.cancel_pct?.toFixed(1) ?? "—"}%</span>
              <span className="text-right text-gray-500">{a.flights?.toLocaleString() ?? "—"}</span>
            </div>
          ))}
        </Card>

        <Card>
          <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">Top 10 riskiest routes</h3>
          <div className="grid grid-cols-4 gap-2 text-xs text-gray-600 uppercase tracking-wider pb-2 border-b border-gray-800">
            <span className="col-span-2">Route</span>
            <span className="text-right">Risk</span>
            <span className="text-right">Airlines</span>
          </div>
          {data.top_routes.map((r, i) => (
            <div key={`${r.src}-${r.dst}`} className="grid grid-cols-4 gap-2 text-sm py-2.5 border-b border-gray-800/50 last:border-0">
              <span className="col-span-2 flex items-center gap-2">
                <span className="text-gray-600 text-xs w-4">{i + 1}</span>
                <span className="text-white font-medium">{r.src}</span>
                <span className="text-gray-600">→</span>
                <span className="text-white font-medium">{r.dst}</span>
              </span>
              <span className="text-right"><RiskBadge risk={r.risk} /></span>
              <span className="text-right text-gray-400">{r.airlines}</span>
            </div>
          ))}
        </Card>

        <Card className="lg:col-span-2">
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">

            <div className="lg:col-span-3">
              <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-1">Click two airports to instant-price a route</h3>
              <p className="text-xs text-gray-600 mb-3">
                {!pricerOrigin && "Click any airport to set origin."}
                {pricerOrigin && !pricerDest && <span>Origin: <span className="text-white font-medium">{pricerOrigin}</span> — click another for destination.</span>}
                {pricerOrigin && pricerDest && <span><span className="text-white font-medium">{pricerOrigin}</span> → <span className="text-white font-medium">{pricerDest}</span>. Click again to start new.</span>}
              </p>

              {(() => {
                const sorted = [...data.scatter].sort((a, b) => b.flights - a.flights);
                const visible = sorted.slice(0, 40);
                const topBetweenness = Math.max(...visible.map((p) => p.betweenness), 0.01);
                const topDelay = Math.max(...visible.map((p) => p.delay), 1);
                const labelSet = new Set(sorted.slice(0, 10).map((p) => p.airport));

                return (
                  <div className="relative w-full h-80 bg-gray-800/30 rounded-xl overflow-hidden border border-gray-800">
                    <span className="absolute bottom-2 left-1/2 -translate-x-1/2 text-[10px] text-gray-600">Betweenness Centrality →</span>
                    <span className="absolute left-2 top-1/2 -translate-y-1/2 -rotate-90 text-[10px] text-gray-600 origin-center">Avg Delay (min) →</span>

                    {visible.map((p) => {
                      const x = Math.min((p.betweenness / topBetweenness) * 85 + 8, 95);
                      const y = Math.max(92 - (p.delay / topDelay) * 80, 5);
                      const isSelected = p.airport === pricerOrigin || p.airport === pricerDest;
                      const dotColor = p.risk > 0.6 ? "#ef4444" : p.risk > 0.3 ? "#f59e0b" : "#10b981";

                      return (
                        <div key={p.airport} className="absolute group cursor-pointer"
                          style={{
                            left: `${x}%`, top: `${y}%`,
                            transform: "translate(-50%, -50%)",
                            zIndex: isSelected ? 20 : labelSet.has(p.airport) ? 10 : 1,
                          }}
                          onClick={() => handleScatterClick(p.airport)}>
                          <div className="rounded-full"
                            style={{
                              width: isSelected ? "18px" : "12px",
                              height: isSelected ? "18px" : "12px",
                              backgroundColor: dotColor,
                              opacity: isSelected ? 1 : 0.75,
                              border: isSelected ? "2px solid white" : "none",
                              boxShadow: isSelected ? `0 0 10px ${dotColor}` : "none",
                            }} />
                          
                          {labelSet.has(p.airport) && (
                            <span className="absolute left-1/2 -translate-x-1/2 -top-4 text-[9px] font-semibold text-gray-400 pointer-events-none whitespace-nowrap">
                              {p.airport}
                            </span>
                          )}
                          
                          <div className="hidden group-hover:block absolute bottom-full left-1/2 -translate-x-1/2 mb-2 px-2 py-1 rounded bg-gray-900 border border-gray-700 text-[10px] text-white whitespace-nowrap z-30">
                            <span className="font-medium">{p.airport}</span> — {p.delay.toFixed(0)}min, {p.cancel.toFixed(1)}% cancel, risk {(p.risk * 100).toFixed(0)}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                );
              })()}
              <p className="text-[10px] text-gray-700 mt-1">Showing top 40 airports by traffic volume. Color = risk level.</p>
            </div>

            <div className="lg:col-span-2">
              <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-3">Instant route pricer</h3>
              <div className="mb-4">
                <label className="text-[10px] text-gray-500 uppercase tracking-wider">Month</label>
                <div className="relative mt-1">
                  <select value={pricerMonth} onChange={(e) => {
                    const m = Number(e.target.value);
                    setPricerMonth(m);
                    if (pricerOrigin && pricerDest) runQuickPrice(pricerOrigin, pricerDest, m);
                  }}
                    className="w-full rounded-lg border border-gray-700 bg-gray-800 px-3 py-1.5 pr-8 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600 appearance-none cursor-pointer">
                    {MONTH_NAMES.slice(1).map((m, i) => <option key={i + 1} value={i + 1}>{m}</option>)}
                  </select>
                  <svg className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 w-3 h-3 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
                </div>
              </div>

              {pricerLoading && <p className="text-sm text-gray-500 animate-pulse">Calculating route risk...</p>}

              {pricerQuote && !pricerLoading && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-lg">
                    <span className="text-white font-bold">{pricerQuote.origin}</span>
                    <span className="text-gray-600">→</span>
                    <span className="text-white font-bold">{pricerQuote.destination}</span>
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-xl bg-gray-800/50 p-3 text-center">
                      <p className="text-[10px] text-gray-500 uppercase">Risk Score</p>
                      <p className="text-xl font-bold text-white">{(pricerQuote.triprisk * 100).toFixed(1)}</p>
                    </div>
                    <div className="rounded-xl bg-gray-800/50 p-3 text-center">
                      <p className="text-[10px] text-gray-500 uppercase">Premium</p>
                      <p className="text-xl font-bold text-white">${pricerQuote.final_premium.toFixed(2)}</p>
                    </div>
                    <div className="rounded-xl bg-gray-800/50 p-3 text-center">
                      <p className="text-[10px] text-gray-500 uppercase">P(claim)</p>
                      <p className="text-xl font-bold text-white">{(pricerQuote.p_claim_final * 100).toFixed(2)}%</p>
                    </div>
                    <div className="rounded-xl bg-gray-800/50 p-3 text-center">
                      <p className="text-[10px] text-gray-500 uppercase">Percentile</p>
                      <p className="text-xl font-bold text-white">{pricerQuote.percentile.toFixed(0)}th</p>
                    </div>
                  </div>

                  <div>
                    <p className="text-xs text-gray-500 uppercase tracking-wider mb-2">Key drivers</p>
                    {pricerQuote.why_drivers.map((d, i) => (
                      <div key={i} className="flex gap-2 mb-1.5">
                        <span className="mt-1 w-1 h-1 rounded-full bg-gray-500 shrink-0" />
                        <p className="text-xs text-gray-400 leading-relaxed">{d}</p>
                      </div>
                    ))}
                  </div>

                  <Link href="/quote"
                    className="block text-center text-xs text-gray-500 hover:text-white transition border border-gray-800 rounded-lg py-2">
                    Open full quote →
                  </Link>
                </div>
              )}

              {!pricerQuote && !pricerLoading && (
                <div className="text-center py-8">
                  <p className="text-sm text-gray-600 mb-2">Click two airports on the scatter plot.</p>
                  <p className="text-xs text-gray-700">First click = origin, second = destination.</p>
                </div>
              )}
            </div>
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div>
              <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">Airport explorer</h3>
              <select value={selectedAirport} onChange={(e) => loadAirport(e.target.value)}
                className="w-full rounded-lg border border-gray-700 bg-gray-800 px-3 py-2.5 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600 appearance-none cursor-pointer"
                style={{ backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='%236b7280' d='M6 8L1 3h10z'/%3E%3C/svg%3E")`, backgroundRepeat: "no-repeat", backgroundPosition: "right 12px center" }}>
                <option value="">Select an airport...</option>
                {data.scatter.map((p) => (
                  <option key={p.airport} value={p.airport}>{p.airport}</option>
                ))}
              </select>

              {airportDetail && (
                <div className="mt-5 space-y-4">
                  <div className="flex items-center gap-3">
                    <span className="text-2xl font-bold text-white">{airportDetail.airport}</span>
                    <RiskBadge risk={airportDetail.risk} />
                    <span className="text-xs text-gray-500">{airportDetail.connections} connections</span>
                  </div>

                  <div className="space-y-2.5">
                    {[
                      { label: "Betweenness", value: airportDetail.centrality.betweenness, max: 0.15, color: "#4C78A8", fmt: (v: number) => v.toFixed(4) },
                      { label: "Degree", value: airportDetail.centrality.degree, max: 0.5, color: "#F58518", fmt: (v: number) => v.toFixed(4) },
                      { label: "Network Risk", value: airportDetail.risk, max: 1, color: airportDetail.risk > 0.6 ? "#ef4444" : "#f59e0b", fmt: (v: number) => `${(v * 100).toFixed(1)}%` },
                      ...(airportDetail.delay_stats ? [
                        { label: "Avg Delay", value: airportDetail.delay_stats.avg_dep_delay, max: 30, color: "#E45756", fmt: (v: number) => `${v.toFixed(1)} min` },
                        { label: "Cancel Rate", value: airportDetail.delay_stats.cancel_rate, max: 5, color: "#9D755D", fmt: (v: number) => `${v.toFixed(2)}%` },
                        { label: "% Delayed", value: airportDetail.delay_stats.pct_delayed, max: 40, color: "#72B7B2", fmt: (v: number) => `${v.toFixed(1)}%` },
                        { label: "Weather Delay", value: airportDetail.delay_stats.avg_weather_delay, max: 10, color: "#4C78A8", fmt: (v: number) => `${v.toFixed(1)} min` },
                      ] : []),
                    ].map((row) => (
                      <div key={row.label} className="flex items-center justify-between">
                        <span className="text-xs text-gray-500 w-28">{row.label}</span>
                        <MiniBar value={row.value} max={row.max} color={row.color} />
                        <span className="text-xs text-gray-400 w-16 text-right">{row.fmt(row.value)}</span>
                      </div>
                    ))}
                  </div>

                  {airportDetail.delay_stats && (
                    <p className="text-xs text-gray-600 border-t border-gray-800 pt-3">
                      {airportDetail.delay_stats.total_flights.toLocaleString()} annual flights · PageRank: {airportDetail.centrality.pagerank.toFixed(6)}
                    </p>
                  )}
                </div>
              )}

              {!airportDetail && (
                <p className="text-sm text-gray-600 mt-4">Click an airport from the tables or scatter plot.</p>
              )}
            </div>

            <div>
              <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">Risk distribution</h3>
              <p className="text-xs text-gray-600 mb-3">Airport risk scores across the network.</p>

              {(() => {
                const bins = 10;
                const counts = Array(bins).fill(0) as number[];
                data.scatter.forEach((p) => {
                  const idx = Math.min(Math.floor(p.risk * bins), bins - 1);
                  counts[idx]++;
                });
                const maxCount = Math.max(...counts, 1);
                return (
                  <>
                    <div className="flex items-end gap-1 h-36">
                      {counts.map((c, i) => {
                        const hPct = c > 0 ? Math.max((c / maxCount) * 100, 4) : 0;
                        const riskMid = (i + 0.5) / bins;
                        const color = riskMid < 0.3 ? "#10b981" : riskMid < 0.6 ? "#f59e0b" : "#ef4444";
                        return (
                          <div key={i} className="flex-1 group relative flex flex-col items-center justify-end h-full">
                            <div className="w-full rounded-t transition-all"
                              style={{ height: `${hPct}%`, backgroundColor: color, opacity: 0.7 }} />
                            {c > 0 && (
                              <span className="absolute -top-4 text-[9px] text-gray-500">{c}</span>
                            )}
                            <div className="hidden group-hover:block absolute bottom-full left-1/2 -translate-x-1/2 mb-1 px-2 py-1 rounded bg-gray-900 border border-gray-700 text-[10px] text-white whitespace-nowrap z-10">
                              {(i * 10)}–{((i + 1) * 10)}%: {c} airports
                            </div>
                          </div>
                        );
                      })}
                    </div>
                    <div className="flex justify-between text-[10px] text-gray-600 mt-1 px-0.5">
                      <span>0%</span>
                      <span>50%</span>
                      <span>100%</span>
                    </div>
                  </>
                );
              })()}

              <div className="mt-4 grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg bg-emerald-950/30 py-2">
                  <p className="text-lg font-bold text-emerald-400">{data.scatter.filter((p) => p.risk < 0.3).length}</p>
                  <p className="text-[10px] text-gray-500">Low risk</p>
                </div>
                <div className="rounded-lg bg-amber-950/30 py-2">
                  <p className="text-lg font-bold text-amber-400">{data.scatter.filter((p) => p.risk >= 0.3 && p.risk < 0.6).length}</p>
                  <p className="text-[10px] text-gray-500">Medium</p>
                </div>
                <div className="rounded-lg bg-red-950/30 py-2">
                  <p className="text-lg font-bold text-red-400">{data.scatter.filter((p) => p.risk >= 0.6).length}</p>
                  <p className="text-[10px] text-gray-500">High risk</p>
                </div>
              </div>
            </div>
          </div>
        </Card>
      </div>

      <p className="text-center text-[11px] text-gray-700 py-6 mt-4">
        AeroRisk · Network Risk Dashboard · MadData Hackathon 2025
      </p>
    </div>
  );
}
