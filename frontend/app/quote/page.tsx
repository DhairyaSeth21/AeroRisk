"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { fetchAirports, fetchQuote } from "@/lib/api";
import { QuoteResponse } from "@/lib/types";
import { MONTH_NAMES, COMPONENT_LABELS, COMPONENT_COLORS } from "@/lib/constants";

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`rounded-2xl border border-gray-800 bg-gray-900 p-6 ${className}`}>
      {children}
    </div>
  );
}

function Speedometer({ value, label }: { value: number; label: string }) {
  const pct = Math.min(Math.max(value, 0), 100);
  const riskLevel = pct < 8 ? "Low Risk" : pct < 20 ? "Moderate" : "High Risk";
  const riskColor = pct < 8 ? "#10b981" : pct < 20 ? "#f59e0b" : "#ef4444";

  const cx = 150, cy = 120, r = 95, stroke = 18;
  const circumference = Math.PI * r;
  const filled = (pct / 100) * circumference;
  const gap = circumference - filled;

  const endAngle = Math.PI + (pct / 100) * Math.PI;
  const dotX = cx + r * Math.cos(endAngle);
  const dotY = cy + r * Math.sin(endAngle);

  return (
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 300 180" className="w-full max-w-[380px]">
        <defs>
          <linearGradient id="gaugeGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#10b981" />
            <stop offset="35%" stopColor="#eab308" />
            <stop offset="100%" stopColor="#ef4444" />
          </linearGradient>
        </defs>

        <path d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
          fill="none" stroke="#1f2937" strokeWidth={stroke} strokeLinecap="round" />

        <path d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
          fill="none" stroke="url(#gaugeGrad)" strokeWidth={stroke} strokeLinecap="round" opacity="0.08" />

        {pct > 0.3 && (
          <path d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
            fill="none" stroke="url(#gaugeGrad)" strokeWidth={stroke} strokeLinecap="round"
            strokeDasharray={`${filled} ${gap}`} />
        )}

        {pct > 0.3 && (
          <>
            <circle cx={dotX} cy={dotY} r="14" fill="white" opacity="0.12" />
            <circle cx={dotX} cy={dotY} r="10" fill="white" opacity="0.25" />
            <circle cx={dotX} cy={dotY} r="6" fill="white" />
          </>
        )}

        <text x={cx - r - 2} y={cy + 18} textAnchor="middle" className="fill-gray-600" style={{ fontSize: "10px" }}>0%</text>
        <text x={cx} y={cy - r - 8} textAnchor="middle" className="fill-gray-600" style={{ fontSize: "10px" }}>50%</text>
        <text x={cx + r + 2} y={cy + 18} textAnchor="middle" className="fill-gray-600" style={{ fontSize: "10px" }}>100%</text>

        <text x={cx} y={cy + 6} textAnchor="middle" className="fill-white font-bold" style={{ fontSize: "40px" }}>
          {pct.toFixed(1)}%
        </text>
        <text x={cx} y={cy + 24} textAnchor="middle" className="fill-gray-500" style={{ fontSize: "11px" }}>
          {label}
        </text>
      </svg>

      <span className="-mt-2 inline-block px-3 py-0.5 rounded-full text-xs font-semibold"
        style={{ backgroundColor: riskColor + "20", color: riskColor }}>
        {riskLevel}
      </span>
    </div>
  );
}

function RiskBar({ name, value, weight }: { name: string; value: number; weight: number }) {
  const weighted = value * weight;
  const pct = Math.min(weighted * 100, 100);
  const label = COMPONENT_LABELS[name] || name;
  const barColor = COMPONENT_COLORS[name] || "#6b7280";

  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-gray-400">{label}</span>
        <span className="text-gray-500">{(value * 100).toFixed(0)}%</span>
      </div>
      <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
        <div className="h-full rounded-full transition-all duration-500" style={{ width: `${pct * 3}%`, backgroundColor: barColor }} />
      </div>
    </div>
  );
}

function DeltaRow({ label, formula, ml }: { label: string; formula: number; ml: number }) {
  const delta = ml - formula;
  const sign = delta >= 0 ? "+" : "";
  const deltaColor = delta > 0 ? "text-red-400" : delta < 0 ? "text-emerald-400" : "text-gray-500";

  return (
    <div className="grid grid-cols-4 gap-2 text-sm py-2 border-b border-gray-800 last:border-0">
      <span className="text-gray-400">{label}</span>
      <span className="text-gray-500 text-right">{(formula * 100).toFixed(2)}%</span>
      <span className="text-white text-right font-medium">{(ml * 100).toFixed(2)}%</span>
      <span className={`text-right font-medium ${deltaColor}`}>{sign}{(delta * 100).toFixed(2)}%</span>
    </div>
  );
}

export default function QuotePage() {
  const [airports, setAirports] = useState<string[]>([]);
  const [origin, setOrigin] = useState("JFK");
  const [destination, setDestination] = useState("LAX");
  const [month, setMonth] = useState(1);
  const [flatPrice, setFlatPrice] = useState(20);
  const [quote, setQuote] = useState<QuoteResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchAirports().then(setAirports).catch(() => setError("Failed to load airports"));
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (origin === destination) { setError("Origin and destination must be different."); return; }
    setError("");
    setLoading(true);
    try {
      const q = await fetchQuote(origin, destination, month, flatPrice);
      setQuote(q);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to get quote");
    } finally {
      setLoading(false);
    }
  }

  if (!quote) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center px-4">
        <div className="w-full max-w-md">
          <div className="text-center mb-10">
            <h1 className="text-3xl font-bold text-white mb-2">AeroRisk</h1>
            <p className="text-gray-500 text-sm">
              ML-powered route risk pricing for travel insurance underwriters.
            </p>
          </div>

          <Card>
            <form onSubmit={handleSubmit} className="space-y-5">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs uppercase tracking-wider text-gray-500 mb-1.5">From</label>
                  <div className="relative">
                    <select value={origin} onChange={(e) => setOrigin(e.target.value)}
                      className="w-full rounded-lg border border-gray-700 bg-gray-800 px-3 py-2.5 pr-8 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600 appearance-none cursor-pointer">
                      {airports.map((a) => <option key={a} value={a}>{a}</option>)}
                    </select>
                    <svg className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
                  </div>
                </div>
                <div>
                  <label className="block text-xs uppercase tracking-wider text-gray-500 mb-1.5">To</label>
                  <div className="relative">
                    <select value={destination} onChange={(e) => setDestination(e.target.value)}
                      className="w-full rounded-lg border border-gray-700 bg-gray-800 px-3 py-2.5 pr-8 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600 appearance-none cursor-pointer">
                      {airports.map((a) => <option key={a} value={a}>{a}</option>)}
                    </select>
                    <svg className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs uppercase tracking-wider text-gray-500 mb-1.5">Month</label>
                  <div className="relative">
                    <select value={month} onChange={(e) => setMonth(Number(e.target.value))}
                      className="w-full rounded-lg border border-gray-700 bg-gray-800 px-3 py-2.5 pr-8 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600 appearance-none cursor-pointer">
                      {MONTH_NAMES.slice(1).map((m, i) => (
                        <option key={i + 1} value={i + 1}>{m}</option>
                      ))}
                    </select>
                    <svg className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
                  </div>
                </div>
                <div>
                  <label className="block text-xs uppercase tracking-wider text-gray-500 mb-1.5">Your flat rate</label>
                  <div className="relative">
                    <span className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500 text-sm">$</span>
                    <input type="number" min={5} max={100} step={1} value={flatPrice}
                      onChange={(e) => setFlatPrice(Number(e.target.value))}
                      className="w-full rounded-lg border border-gray-700 bg-gray-800 pl-7 pr-3 py-2.5 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600" />
                  </div>
                </div>
              </div>

              {error && <p className="text-sm text-red-400">{error}</p>}

              <button type="submit" disabled={loading || airports.length === 0}
                className="w-full rounded-lg bg-white text-gray-900 hover:bg-gray-200 disabled:opacity-40 disabled:cursor-not-allowed px-4 py-2.5 text-sm font-semibold transition">
                {loading ? "Analyzing route risk..." : "Price This Route"}
              </button>
            </form>
          </Card>

          <p className="text-center text-[11px] text-gray-600 mt-6">
            Powered by 7M BTS flight records · GBM disruption model · Open-Meteo weather data
          </p>
        </div>
      </div>
    );
  }

  const q = quote;
  const gap = flatPrice - q.final_premium;
  const disruptionPct = q.p_claim_final * 100;
  const riskScore = q.triprisk * 100;
  const marginPct = flatPrice > 0 ? (gap / flatPrice) * 100 : 0;

  let bannerBg: string, bannerBorder: string, bannerHeadline: string, bannerSub: string;
  if (gap > 3) {
    bannerBg = "bg-emerald-950/50";
    bannerBorder = "border-emerald-800/60";
    bannerHeadline = "Profitable route at your current flat rate.";
    bannerSub = `Your $${flatPrice.toFixed(0)} flat rate exceeds the $${q.final_premium.toFixed(2)} actuarial price — you retain $${gap.toFixed(2)} margin per policy on this route.`;
  } else if (gap < -3) {
    bannerBg = "bg-red-950/50";
    bannerBorder = "border-red-800/60";
    bannerHeadline = "Loss exposure — your flat rate underprices this route.";
    bannerSub = `Actuarial risk is $${q.final_premium.toFixed(2)} but you charge $${flatPrice.toFixed(0)} — you lose $${Math.abs(gap).toFixed(2)} per policy. Consider adjusting.`;
  } else {
    bannerBg = "bg-amber-950/40";
    bannerBorder = "border-amber-800/50";
    bannerHeadline = "Break-even — flat rate roughly matches actuarial risk.";
    bannerSub = `Your $${flatPrice.toFixed(0)} rate is within $${Math.abs(gap).toFixed(2)} of the risk-based price. Minimal margin or loss.`;
  }

  const compEntries = Object.entries(q.components).sort(
    ([a], [b]) => (q.components[b as keyof typeof q.components] * (q.weights[b] || 0))
      - (q.components[a as keyof typeof q.components] * (q.weights[a] || 0))
  );

  return (
    <div className="min-h-screen px-6 lg:px-10 xl:px-16 py-6">

      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-5">
          <Link href="/" className="text-sm font-semibold text-gray-400 hover:text-white transition tracking-widest">AERORISK</Link>
          <button onClick={() => setQuote(null)}
            className="text-xs text-gray-500 hover:text-gray-300 transition">
            ← New search
          </button>
          <Link href="/simulate" className="text-xs text-gray-600 hover:text-gray-400 transition">Simulator</Link>
          <Link href="/dashboard" className="text-xs text-gray-600 hover:text-gray-400 transition">Dashboard</Link>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-white font-bold text-lg tracking-wide">{q.origin}</span>
          <span className="text-gray-600 text-sm">&#9992;</span>
          <span className="text-white font-bold text-lg tracking-wide">{q.destination}</span>
          <span className="text-gray-500 text-sm ml-1">{MONTH_NAMES[q.month]}</span>
        </div>
      </div>

      <div className="rounded-xl bg-gray-900/60 border border-gray-800/50 px-5 py-3 mb-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="inline-block w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          <span className="text-xs text-gray-400">
            Priced by <span className="text-gray-300 font-medium">GradientBoosting v4</span> trained on <span className="text-gray-300 font-medium">7M BTS flights</span> across 348 airports
          </span>
        </div>
        <span className="text-xs text-gray-600">
          Network graph · Weather API · Actuarial loadings · {q.freq_source === "ml_model" ? "ML active" : "Formula fallback"}
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

        {
}
        <div className="space-y-6">

          <Card className="pb-4">
            <Speedometer value={disruptionPct} label="Claim probability" />
            <div className="flex justify-center gap-8 mt-2 text-center">
              <div>
                <p className="text-2xl font-bold text-white">{riskScore.toFixed(1)}</p>
                <p className="text-xs text-gray-500">Risk Score / 100</p>
              </div>
              <div className="border-l border-gray-800 pl-8">
                <p className="text-2xl font-bold text-white">{q.percentile.toFixed(0)}th</p>
                <p className="text-xs text-gray-500">Percentile</p>
              </div>
              <div className="border-l border-gray-800 pl-8">
                <p className="text-2xl font-bold text-white">{q.expected_delay_min.toFixed(0)}<span className="text-sm font-normal text-gray-500"> min</span></p>
                <p className="text-xs text-gray-500">Expected delay</p>
              </div>
            </div>
          </Card>

          <Card>
            <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">Risk component breakdown</h3>
            <div className="space-y-3">
              {compEntries.map(([key, val]) => (
                <RiskBar key={key} name={key} value={val} weight={q.weights[key] || 0} />
              ))}
            </div>
          </Card>

          <Card>
            <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">Route risk drivers</h3>
            <div className="space-y-3">
              {q.why_drivers.map((driver, i) => (
                <div key={i} className="flex gap-3">
                  <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-gray-500 shrink-0" />
                  <p className="text-sm text-gray-300 leading-relaxed">{driver}</p>
                </div>
              ))}
            </div>
            <p className="text-xs text-gray-600 mt-5">
              A flat rate ignores all of this — same price for every route, season, and network topology.
            </p>
          </Card>

          <Card>
            <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">Payout exposure per claim</h3>
            <div className="grid grid-cols-2 gap-4">
              {[
                { label: "3-6 hour delay", value: q.payout_scenarios.delay_3hr.payout, desc: "Meals & incidentals" },
                { label: "Overnight delay", value: q.payout_scenarios.delay_overnight.payout, desc: "Meals + hotel" },
                { label: "Cancellation", value: q.payout_scenarios.cancellation.payout, desc: "Meals + rebooking" },
                { label: "Cancel + overnight", value: q.payout_scenarios.cancel_overnight.payout, desc: "Full coverage" },
              ].map((s) => (
                <div key={s.label}>
                  <p className="text-xs text-gray-500">{s.label}</p>
                  <p className="text-xl font-semibold text-white">${s.value.toFixed(0)}</p>
                  <p className="text-xs text-gray-600">{s.desc}</p>
                </div>
              ))}
            </div>
            <div className="mt-4 pt-4 border-t border-gray-800 flex justify-between text-sm">
              <span className="text-gray-500">Weighted avg payout per claim</span>
              <span className="text-white font-medium">${q.expected_payout.toFixed(2)}</span>
            </div>
          </Card>
        </div>

        {
}
        <div className="space-y-6">

          <div className={`rounded-2xl ${bannerBg} border ${bannerBorder} px-6 py-6`}>
            <h2 className="text-xl md:text-2xl font-bold text-white leading-tight">{bannerHeadline}</h2>
            <p className="text-sm text-gray-400 mt-2">{bannerSub}</p>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <Card className="text-center">
              <p className="text-xs text-gray-500 uppercase tracking-wider mb-2">Actuarial premium</p>
              <p className="text-4xl font-bold text-white">${q.final_premium.toFixed(2)}</p>
              <p className="text-xs text-gray-500 mt-2">{q.premium_pct_of_ticket.toFixed(1)}% of ${q.ticket_price.toFixed(0)} ticket</p>
            </Card>
            <Card className="text-center">
              <p className="text-xs text-gray-500 uppercase tracking-wider mb-2">Your flat rate</p>
              <p className="text-4xl font-bold text-white">${flatPrice.toFixed(2)}</p>
              {gap > 0.5 ? (
                <p className="text-xs text-emerald-400 mt-2 font-medium">+${gap.toFixed(2)} margin ({marginPct.toFixed(0)}% profit)</p>
              ) : gap < -0.5 ? (
                <p className="text-xs text-red-400 mt-2 font-medium">-${Math.abs(gap).toFixed(2)} loss per policy</p>
              ) : (
                <p className="text-xs text-gray-500 mt-2">Break-even</p>
              )}
            </Card>
          </div>

          <Card className="py-4 px-6">
            <div className="flex items-center justify-between">
              <span className="text-xs text-gray-500 uppercase tracking-wider">Adjust your flat rate</span>
              <div className="flex items-center gap-2">
                <span className="text-gray-500 text-sm">$</span>
                <input type="number" min={5} max={100} step={1} value={flatPrice}
                  onChange={(e) => setFlatPrice(Number(e.target.value))}
                  className="w-20 rounded-lg border border-gray-700 bg-gray-800 px-3 py-1.5 text-sm text-center text-white focus:outline-none focus:ring-1 focus:ring-gray-600" />
              </div>
            </div>
          </Card>

          {q.ml_impact && (
            <Card>
              <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-1">ML model vs formula baseline</h3>
              <p className="text-xs text-gray-600 mb-4">
                The GradientBoosting model (23 features, 7M training rows) learns non-linear patterns that simple actuarial formulas miss — seasonal interactions, hub cascade effects, and carrier-specific risk.
              </p>

              <div className="grid grid-cols-4 gap-2 text-xs text-gray-500 uppercase tracking-wider pb-2 border-b border-gray-800">
                <span>Metric</span>
                <span className="text-right">Formula</span>
                <span className="text-right">ML Model</span>
                <span className="text-right">Delta</span>
              </div>

              <DeltaRow label="P(severe delay)" formula={q.ml_impact.formula_p_severe} ml={q.ml_impact.ml_p_severe} />
              <DeltaRow label="P(cancellation)" formula={q.ml_impact.formula_p_cancel} ml={q.ml_impact.ml_p_cancel} />
              <DeltaRow label="P(any claim)" formula={q.ml_impact.formula_p_claim} ml={q.ml_impact.ml_p_claim} />

              <div className="mt-4 rounded-xl bg-gray-800/50 px-4 py-3">
                {q.ml_impact.delta_p_claim > 0 ? (
                  <p className="text-sm text-gray-300">
                    ML detects <span className="font-semibold text-red-400">{(Math.abs(q.ml_impact.delta_p_claim) * 100).toFixed(2)}% higher risk</span> than the formula — hidden patterns in flight data suggest this route is riskier than averages imply. Pricing should reflect this.
                  </p>
                ) : q.ml_impact.delta_p_claim < 0 ? (
                  <p className="text-sm text-gray-300">
                    ML detects <span className="font-semibold text-emerald-400">{(Math.abs(q.ml_impact.delta_p_claim) * 100).toFixed(2)}% lower risk</span> than the formula — this route is safer than simple statistics suggest. You can price more competitively here.
                  </p>
                ) : (
                  <p className="text-sm text-gray-500">Formula and ML agree on this route.</p>
                )}
              </div>
            </Card>
          )}

          <Card>
            <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">Actuarial premium breakdown</h3>
            <div className="space-y-2.5 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">P(claimable event)</span>
                <span className="text-gray-300">{(q.p_claim_final * 100).toFixed(2)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500 pl-4">P(severe delay &gt;3hr)</span>
                <span className="text-gray-500">{(q.p_severe_delay * 100).toFixed(2)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500 pl-4">P(cancellation)</span>
                <span className="text-gray-500">{(q.p_cancel * 100).toFixed(2)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Avg payout per claim</span>
                <span className="text-gray-300">${q.expected_payout.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Expected loss (freq x severity)</span>
                <span className="text-gray-300">${q.expected_loss.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Loadings (LAE + risk + cat + reins)</span>
                <span className="text-gray-300">${(q.loadings.lae + q.loadings.risk_load + q.loadings.cat_load + q.loadings.reinsurance).toFixed(2)}</span>
              </div>
              <div className="border-t border-gray-800 pt-2 flex justify-between">
                <span className="text-gray-300 font-medium">Gross premium</span>
                <span className="text-white font-semibold">${q.final_premium.toFixed(2)}</span>
              </div>
              {q.bounds_applied === "floor" && (
                <p className="text-xs text-gray-600">Floor applied ($7.00 minimum premium).</p>
              )}
            </div>
          </Card>

          <Card>
            <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-3">Data sources & methodology</h3>
            <ul className="space-y-2 text-sm text-gray-400">
              <li><span className="text-gray-500">Flight data:</span> 7M US domestic flights (BTS 2024)</li>
              <li><span className="text-gray-500">Weather:</span> Open-Meteo historical archive {q.weather_data.live ? "(live API)" : "(heuristic)"}</li>
              <li><span className="text-gray-500">Ticket estimate:</span> {q.ticket_source === "amadeus_live" ? "Amadeus GDS (live)" : `Distance-based ($${q.ticket_price.toFixed(0)}, ${q.route_distance.toFixed(0)} mi)`}</li>
              <li><span className="text-gray-500">Disruption model:</span> GradientBoosting v4, 23 features, {q.freq_source}</li>
              <li><span className="text-gray-500">Network graph:</span> 348 airports, 3,400+ routes — PageRank + betweenness centrality</li>
              <li><span className="text-gray-500">Pricing formula:</span> E[Loss] + LAE + RiskLoad + CatLoad + Reins, divided by (1 - Expense - Profit)</li>
            </ul>
          </Card>

        </div>
      </div>

      <p className="text-center text-[11px] text-gray-700 py-6 mt-4">
        AeroRisk · Network-Aware Travel Insurance Pricing Engine · MadData Hackathon 2025
      </p>
    </div>
  );
}
