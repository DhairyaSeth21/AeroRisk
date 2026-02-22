import Link from "next/link";

function StatBadge({ value, label }: { value: string; label: string }) {
  return (
    <div className="text-center">
      <p className="text-3xl md:text-4xl font-bold text-white">{value}</p>
      <p className="text-xs text-gray-500 mt-1 uppercase tracking-wider">{label}</p>
    </div>
  );
}

export default function LandingPage() {
  return (
    <div className="min-h-screen">
      
      <nav className="flex items-center justify-between px-6 lg:px-12 py-5">
        <span className="text-sm font-semibold text-gray-400 tracking-widest">AERORISK</span>
        <div className="flex items-center gap-6">
          <Link href="/quote" className="text-xs text-gray-500 hover:text-gray-300 transition">Quote</Link>
          <Link href="/simulate" className="text-xs text-gray-500 hover:text-gray-300 transition">Simulator</Link>
          <Link href="/dashboard" className="text-xs text-gray-500 hover:text-gray-300 transition">Dashboard</Link>
        </div>
      </nav>

      <section className="px-6 lg:px-12 pt-16 pb-20 max-w-5xl mx-auto text-center">
        <div className="inline-flex items-center gap-2 rounded-full border border-gray-800 bg-gray-900/60 px-4 py-1.5 mb-6">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          <span className="text-xs text-gray-400">Live — 348 US airports covered</span>
        </div>

        <h1 className="text-4xl md:text-6xl font-bold text-white leading-tight mb-5">
          Know your margin on<br />every route you cover.
        </h1>
        <p className="text-lg text-gray-400 max-w-2xl mx-auto mb-10 leading-relaxed">
          AeroRisk shows you the risk-based premium for any route, any month — so you can see
          exactly where your flat rate is printing money, and where it&apos;s bleeding.
        </p>

        <div className="flex items-center justify-center gap-4 mb-16">
          <Link href="/quote"
            className="rounded-lg bg-white text-gray-900 hover:bg-gray-200 px-6 py-3 text-sm font-semibold transition">
            Price a Route
          </Link>
          <Link href="/dashboard"
            className="rounded-lg border border-gray-700 text-gray-300 hover:border-gray-500 hover:text-white px-6 py-3 text-sm font-medium transition">
            Explore the Network
          </Link>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-8 rounded-2xl border border-gray-800 bg-gray-900/50 px-8 py-8">
          <StatBadge value="348" label="US Airports" />
          <StatBadge value="3,400+" label="Route Pairs" />
          <StatBadge value="7M" label="Flights Analyzed" />
          <StatBadge value="5" label="Risk Components" />
        </div>
      </section>

      <section className="px-6 lg:px-12 py-16 max-w-5xl mx-auto">
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-widest mb-2">What you get</h2>
        <p className="text-2xl md:text-3xl font-bold text-white mb-10">
          Route-level pricing intelligence.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          <Link href="/quote" className="group rounded-2xl border border-gray-800 bg-gray-900 p-6 hover:border-gray-600 transition block">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-10 h-10 rounded-lg bg-blue-500/10 flex items-center justify-center">
                <svg className="w-5 h-5 text-blue-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 6v12m-3-2.818l.879.659c1.171.879 3.07.879 4.242 0 1.172-.879 1.172-2.303 0-3.182C13.536 12.219 12.768 12 12 12c-.725 0-1.45-.22-2.003-.659-1.106-.879-1.106-2.303 0-3.182s2.9-.879 4.006 0l.415.33M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
              <h3 className="text-white font-semibold">Route Pricer</h3>
            </div>
            <p className="text-sm text-gray-400 leading-relaxed mb-4">
              Enter any route and month. Instantly see the risk-based premium, compare it against your
              flat rate, and know whether you&apos;re making or losing money on that corridor.
            </p>
            <span className="text-xs text-gray-600 group-hover:text-gray-400 transition">Open pricer →</span>
          </Link>

          <Link href="/simulate" className="group rounded-2xl border border-gray-800 bg-gray-900 p-6 hover:border-gray-600 transition block">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-10 h-10 rounded-lg bg-amber-500/10 flex items-center justify-center">
                <svg className="w-5 h-5 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M10.5 6h9.75M10.5 6a1.5 1.5 0 11-3 0m3 0a1.5 1.5 0 10-3 0M3.75 6H7.5m3 12h9.75m-9.75 0a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m-3.75 0H7.5m9-6h3.75m-3.75 0a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m-9.75 0h9.75" />
                </svg>
              </div>
              <h3 className="text-white font-semibold">Stress Simulator</h3>
            </div>
            <p className="text-sm text-gray-400 leading-relaxed mb-4">
              Crank congestion up, push weather to extremes, or dial both to calm. See how the
              actuarial premium shifts — and how much your flat rate misses.
            </p>
            <span className="text-xs text-gray-600 group-hover:text-gray-400 transition">Open simulator →</span>
          </Link>

          <Link href="/dashboard" className="group rounded-2xl border border-gray-800 bg-gray-900 p-6 hover:border-gray-600 transition block">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-10 h-10 rounded-lg bg-emerald-500/10 flex items-center justify-center">
                <svg className="w-5 h-5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6A2.25 2.25 0 016 3.75h2.25A2.25 2.25 0 0110.5 6v2.25a2.25 2.25 0 01-2.25 2.25H6a2.25 2.25 0 01-2.25-2.25V6zM3.75 15.75A2.25 2.25 0 016 13.5h2.25a2.25 2.25 0 012.25 2.25V18a2.25 2.25 0 01-2.25 2.25H6A2.25 2.25 0 013.75 18v-2.25zM13.5 6a2.25 2.25 0 012.25-2.25H18A2.25 2.25 0 0120.25 6v2.25A2.25 2.25 0 0118 10.5h-2.25a2.25 2.25 0 01-2.25-2.25V6zM13.5 15.75a2.25 2.25 0 012.25-2.25H18a2.25 2.25 0 012.25 2.25V18A2.25 2.25 0 0118 20.25h-2.25A2.25 2.25 0 0113.5 18v-2.25z" />
                </svg>
              </div>
              <h3 className="text-white font-semibold">Network Dashboard</h3>
            </div>
            <p className="text-sm text-gray-400 leading-relaxed mb-4">
              See which airports and routes carry the most risk across your book. Click any two
              airports to instant-price the corridor. Drill into individual hubs.
            </p>
            <span className="text-xs text-gray-600 group-hover:text-gray-400 transition">Open dashboard →</span>
          </Link>
        </div>
      </section>

      <section className="px-6 lg:px-12 py-16 max-w-5xl mx-auto">
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-widest mb-2">Under the hood</h2>
        <p className="text-2xl md:text-3xl font-bold text-white mb-4">
          Every premium is built from real data.
        </p>
        <p className="text-gray-400 text-sm mb-10 max-w-2xl">
          Each route-month quote flows through the same pipeline — no overrides, no manual adjustments.
          The price you see is the price the data supports.
        </p>

        <div className="flex flex-col md:flex-row items-stretch gap-3">
          {[
            { step: "1", title: "Flight history", desc: "7M BTS records — delays, cancellations, carriers per route", color: "border-blue-800/50 bg-blue-950/20" },
            { step: "2", title: "Network graph", desc: "348 airports modeled as a graph — hub failures cascade", color: "border-purple-800/50 bg-purple-950/20" },
            { step: "3", title: "Risk scoring", desc: "5 components: traffic, congestion, weather, delays, mechanical", color: "border-amber-800/50 bg-amber-950/20" },
            { step: "4", title: "ML prediction", desc: "GradientBoosting predicts P(disruption) per route-month", color: "border-red-800/50 bg-red-950/20" },
            { step: "5", title: "Weather data", desc: "Seasonal temperature, precipitation, and wind from Open-Meteo", color: "border-cyan-800/50 bg-cyan-950/20" },
            { step: "6", title: "Premium", desc: "Expected loss + insurance loadings = your risk-based rate", color: "border-emerald-800/50 bg-emerald-950/20" },
          ].map((s) => (
            <div key={s.step} className={`flex-1 rounded-xl border ${s.color} p-4`}>
              <span className="text-xs font-bold text-gray-600 mb-1 block">Step {s.step}</span>
              <p className="text-sm font-semibold text-white mb-1">{s.title}</p>
              <p className="text-xs text-gray-500 leading-relaxed">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="px-6 lg:px-12 py-16 max-w-5xl mx-auto">
        <div className="rounded-2xl border border-gray-800 bg-gray-900 p-8 md:p-12">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            <div>
              <div className="w-10 h-10 rounded-lg bg-emerald-500/10 flex items-center justify-center mb-4">
                <svg className="w-5 h-5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M2.25 18L9 11.25l4.306 4.307a11.95 11.95 0 015.814-5.519l2.74-1.22m0 0l-5.94-2.28m5.94 2.28l-2.28 5.941" />
                </svg>
              </div>
              <h3 className="text-white font-semibold mb-2">Protect your margins</h3>
              <p className="text-sm text-gray-400 leading-relaxed">
                See which routes your flat rate underprices before claims eat the difference.
                Adjust rates where loss exposure is highest.
              </p>
            </div>
            <div>
              <div className="w-10 h-10 rounded-lg bg-blue-500/10 flex items-center justify-center mb-4">
                <svg className="w-5 h-5 text-blue-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 3v11.25A2.25 2.25 0 006 16.5h2.25M3.75 3h-1.5m1.5 0h16.5m0 0h1.5m-1.5 0v11.25A2.25 2.25 0 0118 16.5h-2.25m-7.5 0h7.5m-7.5 0l-1 3m8.5-3l1 3m0 0l.5 1.5m-.5-1.5h-9.5m0 0l-.5 1.5M9 11.25v1.5M12 9v3.75m3-6v6" />
                </svg>
              </div>
              <h3 className="text-white font-semibold mb-2">Price competitively</h3>
              <p className="text-sm text-gray-400 leading-relaxed">
                On low-risk corridors your flat rate has room to drop. Win more volume
                on routes where the data says you can afford to.
              </p>
            </div>
            <div>
              <div className="w-10 h-10 rounded-lg bg-amber-500/10 flex items-center justify-center mb-4">
                <svg className="w-5 h-5 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" />
                </svg>
              </div>
              <h3 className="text-white font-semibold mb-2">Stress-test your book</h3>
              <p className="text-sm text-gray-400 leading-relaxed">
                Simulate weather shocks and congestion spikes. Know how your portfolio
                performs before the scenario actually hits.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="px-6 lg:px-12 py-20 max-w-5xl mx-auto text-center">
        <h2 className="text-2xl md:text-3xl font-bold text-white mb-4">
          Start pricing routes.
        </h2>
        <p className="text-gray-400 mb-8 max-w-lg mx-auto">
          Pick an origin, destination, and month. You&apos;ll have a risk-based premium in seconds.
        </p>
        <Link href="/quote"
          className="inline-block rounded-lg bg-white text-gray-900 hover:bg-gray-200 px-8 py-3 text-sm font-semibold transition">
          Open Route Pricer
        </Link>
      </section>

      <footer className="px-6 lg:px-12 py-10 border-t border-gray-800/50 max-w-5xl mx-auto">
        <div className="flex flex-col md:flex-row items-center justify-between gap-4">
          <div>
            <span className="text-xs font-semibold text-gray-600 tracking-widest">AERORISK</span>
            <p className="text-xs text-gray-700 mt-1">Network-Aware Travel Insurance Pricing</p>
          </div>
          <p className="text-xs text-gray-700">
            MadData Hackathon 2025
          </p>
        </div>
      </footer>
    </div>
  );
}
