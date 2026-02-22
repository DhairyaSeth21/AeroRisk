"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { fetchAirports, fetchSimulation } from "@/lib/api";
import { SimulateResponse, SimScenarioData } from "@/lib/types";
import { MONTH_NAMES, COMPONENT_LABELS, COMPONENT_COLORS } from "@/lib/constants";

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
        <span className="text-xs text-white font-medium">Simulator</span>
        <Link href="/dashboard" className="text-xs text-gray-600 hover:text-gray-400 transition">Dashboard</Link>
      </div>
    </div>
  );
}

function Metric({ label, value, unit, scenario, scenarioLabel, baselineNum, scenarioNum }: {
  label: string; value: string; unit?: string;
  scenario?: string; scenarioLabel?: string;
  baselineNum?: number; scenarioNum?: number;
}) {
  const scenarioColor =
    baselineNum !== undefined && scenarioNum !== undefined
      ? scenarioNum < baselineNum - 0.001
        ? "text-emerald-400"
        : scenarioNum > baselineNum + 0.001
          ? "text-red-400"
          : "text-gray-300"
      : "text-red-400";

  return (
    <div>
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <div className="flex items-baseline gap-2">
        <span className="text-2xl font-bold text-white">{value}</span>
        {unit && <span className="text-sm text-gray-500">{unit}</span>}
        {scenario && (
          <>
            <span className="text-gray-600 text-sm">→</span>
            <span className={`text-2xl font-bold ${scenarioColor}`}>{scenario}</span>
            {unit && <span className="text-sm text-gray-500">{unit}</span>}
          </>
        )}
      </div>
      {scenarioLabel && <p className="text-xs text-gray-500 mt-0.5">{scenarioLabel}</p>}
    </div>
  );
}

export default function SimulatePage() {
  const [airports, setAirports] = useState<string[]>([]);
  const [origin, setOrigin] = useState("JFK");
  const [destination, setDestination] = useState("LAX");
  const [month, setMonth] = useState(1);
  const [congestionOn, setCongestionOn] = useState(true);
  const [congestionMult, setCongestionMult] = useState(2.0);
  const [weatherOn, setWeatherOn] = useState(true);
  const [weatherMult, setWeatherMult] = useState(1.5);
  const [result, setResult] = useState<SimulateResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchAirports().then(setAirports).catch(() => setError("Failed to load airports"));
  }, []);

  async function runSim() {
    if (origin === destination) { setError("Origin and destination must be different."); return; }
    setError("");
    setLoading(true);
    try {
      const r = await fetchSimulation(
        origin, destination, month,
        congestionOn ? congestionMult : undefined,
        weatherOn ? weatherMult : undefined,
      );
      setResult(r);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setLoading(false);
    }
  }

  const worstScenario: SimScenarioData | null = result
    ? (result.scenarios.combined || result.scenarios.congestion || result.scenarios.weather || null)
    : null;
  const hasScenarios = result && Object.keys(result.scenarios).length > 0;

  const changedComponents = result && worstScenario
    ? Object.keys(result.baseline.components).filter((k) =>
        Math.abs(worstScenario.components[k] - result.baseline.components[k]) > 0.001
      )
    : [];

  const scenarioEntries = result
    ? Object.entries(result.scenarios).map(([key, data]) => ({
        key,
        label: key === "congestion" ? "Congestion" : key === "weather" ? "Weather" : "Combined",
        color: key === "congestion" ? "#F58518" : key === "weather" ? "#E45756" : "#9333ea",
        data,
      }))
    : [];

  return (
    <div className="min-h-screen px-6 lg:px-10 xl:px-16 py-6">
      <Nav />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        <Card>
          <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-5">Simulation inputs</h3>

          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-gray-500 mb-1">Origin</label>
                <div className="relative">
                  <select value={origin} onChange={(e) => setOrigin(e.target.value)}
                    className="w-full rounded-lg border border-gray-700 bg-gray-800 px-3 py-2 pr-8 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600 appearance-none cursor-pointer">
                    {airports.map((a) => <option key={a} value={a}>{a}</option>)}
                  </select>
                  <svg className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 w-3 h-3 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
                </div>
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">Destination</label>
                <div className="relative">
                  <select value={destination} onChange={(e) => setDestination(e.target.value)}
                    className="w-full rounded-lg border border-gray-700 bg-gray-800 px-3 py-2 pr-8 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600 appearance-none cursor-pointer">
                    {airports.map((a) => <option key={a} value={a}>{a}</option>)}
                  </select>
                  <svg className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 w-3 h-3 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
                </div>
              </div>
            </div>

            <div>
              <label className="block text-xs text-gray-500 mb-1">Month</label>
              <div className="relative">
                <select value={month} onChange={(e) => setMonth(Number(e.target.value))}
                  className="w-full rounded-lg border border-gray-700 bg-gray-800 px-3 py-2 pr-8 text-sm text-white focus:outline-none focus:ring-1 focus:ring-gray-600 appearance-none cursor-pointer">
                  {MONTH_NAMES.slice(1).map((m, i) => <option key={i + 1} value={i + 1}>{m}</option>)}
                </select>
                <svg className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 w-3 h-3 text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
              </div>
            </div>

            <div className="border-t border-gray-800 pt-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-gray-300">Hub congestion</span>
                <button onClick={() => setCongestionOn(!congestionOn)}
                  className={`w-10 h-5 rounded-full transition ${congestionOn ? "bg-orange-500" : "bg-gray-700"} relative`}>
                  <span className={`block w-4 h-4 bg-white rounded-full absolute top-0.5 transition ${congestionOn ? "left-5" : "left-0.5"}`} />
                </button>
              </div>
              {congestionOn && (
                <div>
                  <input type="range" min={0.3} max={3} step={0.1} value={congestionMult}
                    onChange={(e) => setCongestionMult(Number(e.target.value))}
                    className="w-full accent-orange-500" />
                  <div className="flex justify-between text-xs text-gray-500">
                    <span>Quieter</span>
                    <span className={`font-medium ${congestionMult < 1 ? "text-emerald-400" : congestionMult > 1 ? "text-orange-400" : "text-gray-400"}`}>
                      {congestionMult.toFixed(1)}x {congestionMult < 1 ? "(calmer)" : congestionMult > 1 ? "(busier)" : "(normal)"}
                    </span>
                    <span>3x</span>
                  </div>
                </div>
              )}
            </div>

            <div className="border-t border-gray-800 pt-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-gray-300">Weather severity</span>
                <button onClick={() => setWeatherOn(!weatherOn)}
                  className={`w-10 h-5 rounded-full transition ${weatherOn ? "bg-red-500" : "bg-gray-700"} relative`}>
                  <span className={`block w-4 h-4 bg-white rounded-full absolute top-0.5 transition ${weatherOn ? "left-5" : "left-0.5"}`} />
                </button>
              </div>
              {weatherOn && (
                <div>
                  <input type="range" min={0.3} max={2.5} step={0.1} value={weatherMult}
                    onChange={(e) => setWeatherMult(Number(e.target.value))}
                    className="w-full accent-red-500" />
                  <div className="flex justify-between text-xs text-gray-500">
                    <span>Clear</span>
                    <span className={`font-medium ${weatherMult < 1 ? "text-emerald-400" : weatherMult > 1 ? "text-red-400" : "text-gray-400"}`}>
                      {weatherMult.toFixed(1)}x {weatherMult < 1 ? "(mild)" : weatherMult > 1 ? "(severe)" : "(normal)"}
                    </span>
                    <span>2.5x</span>
                  </div>
                </div>
              )}
            </div>

            {error && <p className="text-sm text-red-400">{error}</p>}

            <button onClick={runSim} disabled={loading || airports.length === 0}
              className="w-full rounded-lg bg-white text-gray-900 hover:bg-gray-200 disabled:opacity-40 px-4 py-2.5 text-sm font-semibold transition mt-2">
              {loading ? "Running..." : "Run Simulation"}
            </button>

            <p className="text-[10px] text-gray-600 leading-relaxed">
              Simulator uses formula-based actuarial pricing so shocks are fully reflected. The Quote page uses ML-based pricing from the GBM model.
            </p>
          </div>
        </Card>

        <Card>
          <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-5">
            {hasScenarios ? "Impact summary" : "Baseline"}
          </h3>

          {result ? (
            <div className="space-y-5">
              <Metric
                label="Trip Risk Score"
                value={(result.baseline.triprisk * 100).toFixed(1)}
                scenario={hasScenarios && worstScenario ? (worstScenario.triprisk * 100).toFixed(1) : undefined}
                baselineNum={result.baseline.triprisk}
                scenarioNum={worstScenario?.triprisk}
              />
              <Metric
                label="Claim Probability"
                value={`${(result.baseline.p_claim_final * 100).toFixed(2)}%`}
                scenario={hasScenarios && worstScenario ? `${(worstScenario.p_claim_final * 100).toFixed(2)}%` : undefined}
                baselineNum={result.baseline.p_claim_final}
                scenarioNum={worstScenario?.p_claim_final}
              />
              <Metric
                label="Actuarial Premium"
                value={`$${result.baseline.final_premium.toFixed(2)}`}
                scenario={hasScenarios && worstScenario ? `$${worstScenario.final_premium.toFixed(2)}` : undefined}
                scenarioLabel={hasScenarios && worstScenario
                  ? `${worstScenario.final_premium > result.baseline.final_premium ? "+" : ""}${((worstScenario.final_premium / result.baseline.final_premium - 1) * 100).toFixed(0)}% change`
                  : undefined}
                baselineNum={result.baseline.final_premium}
                scenarioNum={worstScenario?.final_premium}
              />
              <Metric
                label="Expected Loss"
                value={`$${result.baseline.expected_loss.toFixed(2)}`}
                scenario={hasScenarios && worstScenario ? `$${worstScenario.expected_loss.toFixed(2)}` : undefined}
                baselineNum={result.baseline.expected_loss}
                scenarioNum={worstScenario?.expected_loss}
              />

              {hasScenarios && worstScenario && (
                <div className={`rounded-xl px-4 py-3 border ${worstScenario.final_premium > result.baseline.final_premium ? "bg-amber-950/30 border-amber-800/40" : "bg-emerald-950/30 border-emerald-800/40"}`}>
                  <p className={`text-sm ${worstScenario.final_premium > result.baseline.final_premium ? "text-amber-200/80" : "text-emerald-200/80"}`}>
                    {worstScenario.final_premium > result.baseline.final_premium
                      ? "A flat-rate insurer absorbs this shock silently."
                      : "Calmer conditions reduce risk — but flat pricing won\u2019t pass savings to customers."}
                    <span className={`block mt-1 font-medium ${worstScenario.final_premium > result.baseline.final_premium ? "text-amber-300" : "text-emerald-300"}`}>
                      Premium {worstScenario.final_premium > result.baseline.final_premium ? "increases" : "decreases"} by{" "}
                      {Math.abs((worstScenario.final_premium / result.baseline.final_premium - 1) * 100).toFixed(0)}% under this scenario — flat pricing doesn&apos;t adjust.
                    </span>
                  </p>
                </div>
              )}

              {!hasScenarios && (
                <div className="rounded-xl bg-gray-800/50 px-4 py-3">
                  <p className="text-sm text-gray-400">
                    Toggle shocks above and re-run to see how congestion and weather affect pricing.
                  </p>
                </div>
              )}

              {scenarioEntries.length > 0 && (
                <div className="border-t border-gray-800 pt-4">
                  <div className="grid grid-cols-4 gap-2 text-xs text-gray-500 uppercase tracking-wider pb-2 border-b border-gray-800">
                    <span>Scenario</span>
                    <span className="text-right">Risk</span>
                    <span className="text-right">P(claim)</span>
                    <span className="text-right">Premium</span>
                  </div>
                  <div className="grid grid-cols-4 gap-2 text-sm py-2 border-b border-gray-800">
                    <span className="text-gray-400">Baseline</span>
                    <span className="text-right text-gray-300">{(result.baseline.triprisk * 100).toFixed(1)}</span>
                    <span className="text-right text-gray-300">{(result.baseline.p_claim_final * 100).toFixed(2)}%</span>
                    <span className="text-right text-gray-300">${result.baseline.final_premium.toFixed(2)}</span>
                  </div>
                  {scenarioEntries.map((s) => {
                    const deltaColor = (scenario: number, baseline: number) =>
                      scenario > baseline + 0.001 ? "text-red-400" : scenario < baseline - 0.001 ? "text-emerald-400" : "text-gray-300";
                    return (
                      <div key={s.key} className="grid grid-cols-4 gap-2 text-sm py-2 border-b border-gray-800 last:border-0">
                        <span style={{ color: s.color }}>{s.label}</span>
                        <span className={`text-right font-medium ${deltaColor(s.data.triprisk, result.baseline.triprisk)}`}>{(s.data.triprisk * 100).toFixed(1)}</span>
                        <span className={`text-right font-medium ${deltaColor(s.data.p_claim_final, result.baseline.p_claim_final)}`}>{(s.data.p_claim_final * 100).toFixed(2)}%</span>
                        <span className={`text-right font-medium ${deltaColor(s.data.final_premium, result.baseline.final_premium)}`}>${s.data.final_premium.toFixed(2)}</span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          ) : (
            <div className="text-center text-gray-600 py-12">
              <p className="text-sm">Run a simulation to see baseline metrics.</p>
            </div>
          )}
        </Card>

        <Card>
          <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-5">
            {hasScenarios ? "Affected components" : "Risk components"}
          </h3>

          {result ? (
            <div className="space-y-5">
              
              {(hasScenarios ? changedComponents : Object.keys(result.baseline.components)).map((key) => {
                const baseVal = result.baseline.components[key];
                const compLabel = COMPONENT_LABELS[key] || key;
                const compColor = COMPONENT_COLORS[key] || "#6b7280";

                return (
                  <div key={key} className="space-y-1.5">
                    <div className="flex justify-between text-xs">
                      <span className="text-gray-400">{compLabel}</span>
                      <span className="text-gray-500">{(baseVal * 100).toFixed(0)}%</span>
                    </div>
                    
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] text-gray-600 w-16 shrink-0">Baseline</span>
                      <div className="flex-1 h-2.5 bg-gray-800 rounded-full overflow-hidden">
                        <div className="h-full rounded-full" style={{ width: `${Math.min(baseVal * 100, 100)}%`, backgroundColor: compColor, opacity: 0.4 }} />
                      </div>
                      <span className="text-[10px] text-gray-500 w-10 text-right">{(baseVal * 100).toFixed(0)}%</span>
                    </div>
                    
                    {scenarioEntries.map((s) => {
                      const sVal = s.data.components[key];
                      const changed = Math.abs(sVal - baseVal) > 0.001;
                      if (!changed) return null;
                      return (
                        <div key={s.key} className="flex items-center gap-2">
                          <span className="text-[10px] w-16 shrink-0" style={{ color: s.color }}>{s.label}</span>
                          <div className="flex-1 h-2.5 bg-gray-800 rounded-full overflow-hidden">
                            <div className="h-full rounded-full" style={{ width: `${Math.min(sVal * 100, 100)}%`, backgroundColor: s.color }} />
                          </div>
                          <span className="text-[10px] text-gray-500 w-10 text-right">{(sVal * 100).toFixed(0)}%</span>
                        </div>
                      );
                    })}
                  </div>
                );
              })}

              {hasScenarios && changedComponents.length === 0 && (
                <p className="text-sm text-gray-600">No components changed under this scenario.</p>
              )}
            </div>
          ) : (
            <div className="text-center text-gray-600 py-12">
              <p className="text-sm">Components will appear after running a simulation.</p>
            </div>
          )}
        </Card>
      </div>

      <p className="text-center text-[11px] text-gray-700 py-6 mt-4">
        AeroRisk · Scenario Simulator · MadData Hackathon 2025
      </p>
    </div>
  );
}
