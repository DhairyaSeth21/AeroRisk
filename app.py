"""
AeroRisk — Streamlit Dashboard
Network-Aware B2C Travel Insurance Pricing Engine

Run: streamlit run app.py
"""

import os
import sys
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))

from src.load_data import load_all
from src.build_graph import build_aviation_graph
from src.metrics import compute_all_metrics
from src.risk_model import compute_airport_risk, compute_route_risk, compute_trip_risk
from src.ml_model import load_models, build_training_features, train_models, save_models
from src.pricing import actuarial_premium
from src.quote import explain_trip_quote
from src.ticket_price_api import is_api_configured

st.set_page_config(
    page_title="AeroRisk — Travel Insurance Pricing",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

_theme_config_path = os.path.join(os.path.dirname(__file__), ".streamlit", "config.toml")

def _read_current_theme():
    try:
        with open(_theme_config_path, "r") as f:
            for line in f:
                if line.strip().startswith("base"):
                    return "dark" if "dark" in line else "light"
    except FileNotFoundError:
        pass
    return "dark"

_current_theme = _read_current_theme()
_is_light = _current_theme == "light"

_dash_color = "rgba(0,0,0,0.25)" if _is_light else "rgba(255,255,255,0.35)"

st.markdown(f"""
<style>
/* Hide sidebar */
[data-testid="stSidebar"] {{ display: none; }}

/* Route info bar */
.route-bar {{
    background: {"rgba(0,0,0,0.03)" if _is_light else "rgba(255,255,255,0.05)"};
    border: 1px solid {"rgba(0,0,0,0.08)" if _is_light else "rgba(255,255,255,0.08)"};
    border-radius: 12px;
    padding: 0.65rem 1.5rem;
    margin-bottom: 1rem;
    text-align: center;
    font-size: 1.3rem;
    font-weight: 600;
    letter-spacing: 1px;
}}
.route-bar .plane-icon {{ display: inline-block; margin: 0 0.5rem; font-size: 1.1rem; }}
.route-bar .dash-line {{
    display: inline-block; width: 50px;
    border-top: 2px dashed {_dash_color};
    vertical-align: middle; margin: 0 0.2rem;
}}

/* Nav row tighter */
div[data-testid="stHorizontalBlock"]:first-of-type {{
    gap: 0.35rem !important; align-items: center;
}}
div[data-testid="stHorizontalBlock"]:first-of-type div.stButton > button {{
    padding: 0.3rem 0.7rem !important;
    font-size: 0.82rem !important;
}}

/* Equal-height columns: stretch all columns and their containers */
div[data-testid="stHorizontalBlock"] {{
    align-items: stretch !important;
}}
div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
    display: flex !important;
    flex-direction: column !important;
}}
div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] > div {{
    flex: 1 !important;
    display: flex !important;
    flex-direction: column !important;
}}
div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] > div > div[data-testid="stVerticalBlockBorderWrapper"] {{
    flex: 1 !important;
    display: flex !important;
    flex-direction: column !important;
}}
div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] > div > div[data-testid="stVerticalBlockBorderWrapper"] > div {{
    flex: 1 !important;
}}
</style>
""", unsafe_allow_html=True)

@st.cache_resource(show_spinner="Loading 7M flight records + building network...")
def load_pipeline():
    data_dir = os.path.join(os.path.dirname(__file__), "data", "raw")
    data = load_all(data_dir)
    G = build_aviation_graph(data["airports"], data["routes"])
    metrics_df = compute_all_metrics(G)
    airport_risk = compute_airport_risk(metrics_df)
    route_risk_df = compute_route_risk(G, airport_risk)
    ml_models = load_models()
    if ml_models is None and data["flights_df"] is not None:
        X, ys, yc, yd = build_training_features(
            data["flights_df"], data["delay_stats"], metrics_df)
        ml_models = train_models(X, ys, yc, yd)
        save_models(ml_models)
    return {
        "G": G, "metrics_df": metrics_df, "airport_risk": airport_risk,
        "route_risk_df": route_risk_df, "delay_stats": data["delay_stats"],
        "ml_models": ml_models, "airports": sorted(G.nodes()), "data": data,
    }

pipe = load_pipeline()
G = pipe["G"]
airport_risk = pipe["airport_risk"]
delay_stats = pipe["delay_stats"]
metrics_df = pipe["metrics_df"]
ml_models = pipe["ml_models"]
airports = pipe["airports"]

@st.cache_resource(show_spinner="Building risk reference distribution...")
def compute_risk_distribution(_G, _airport_risk, _delay_stats):
    import random as _rng
    rng = _rng.Random(42)
    degree_sorted = sorted(_G.degree(), key=lambda x: x[1], reverse=True)
    top_airports = [code for code, _ in degree_sorted[:50]]
    distribution = []
    for _ in range(1000):
        a, b = rng.sample(top_airports, 2)
        m = rng.choice([1, 4, 7, 10])
        result = compute_trip_risk(_G, _airport_risk, a, b, month=m, delay_stats=_delay_stats)
        distribution.append(result["trip_risk"])
    return sorted(distribution)

risk_distribution = compute_risk_distribution(G, airport_risk, delay_stats)

MONTH_NAMES = ["", "January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December"]

PAGE_OPTIONS = ["Get a Quote", "What-If Simulator", "Systemic Risk Dashboard"]

if "page" not in st.session_state:
    st.session_state["page"] = "Get a Quote"

nav_cols = st.columns([1.4, 1, 1.1, 1.4, 0.35])

with nav_cols[0]:
    st.markdown('<p style="font-size:1.1rem;font-weight:700;margin:0;padding:0.25rem 0;'
                'letter-spacing:0.4px">✈️ AeroRisk</p>', unsafe_allow_html=True)

for i, pg in enumerate(PAGE_OPTIONS):
    with nav_cols[i + 1]:
        btn_type = "primary" if st.session_state["page"] == pg else "secondary"
        if st.button(pg, key=f"nav_{pg}", type=btn_type, use_container_width=True):
            st.session_state["page"] = pg
            if pg != "Get a Quote":
                st.session_state.pop("quote_generated", None)
            st.rerun()

with nav_cols[4]:
    if st.button("☀️" if _current_theme == "dark" else "🌙", key="theme_toggle"):
        _new = "light" if _current_theme == "dark" else "dark"
        os.makedirs(os.path.dirname(_theme_config_path), exist_ok=True)
        with open(_theme_config_path, "w") as f:
            f.write(f'[theme]\nbase = "{_new}"\n')
        st.rerun()

page = st.session_state["page"]

if page == "Get a Quote":

    quote_ready = st.session_state.get("quote_generated", False)

    if not quote_ready:
        st.markdown("")
        st.markdown("## Should You Buy Travel Insurance for This Trip?")
        st.caption("Not all trips carry the same risk. Find out if flat insurance overcharges or undercovers you.")
        st.markdown("")

        with st.container(border=True):
            fc1, fc2 = st.columns(2)
            default_origin = airports.index("JFK") if "JFK" in airports else 0
            default_dest = airports.index("LAX") if "LAX" in airports else 1
            with fc1:
                origin = st.selectbox("Origin Airport", airports, index=default_origin)
            with fc2:
                destination = st.selectbox("Destination Airport", airports, index=default_dest)

            fm1, fm2 = st.columns(2)
            with fm1:
                month_name = st.selectbox("Travel Month", MONTH_NAMES[1:], index=0)
                month = MONTH_NAMES.index(month_name)
            with fm2:
                flat_price = st.number_input(
                    "Compare against flat insurance ($)",
                    min_value=5.0, max_value=100.0, value=20.0, step=1.0,
                    help="Typical flat-rate travel insurance costs $15–30 regardless of route")

            if origin == destination:
                st.error("Origin and destination must be different.")
                st.stop()

            if st.button("Get Quote ✈️", type="primary", use_container_width=True):
                with st.spinner("Analyzing route risk..."):
                    q = explain_trip_quote(G, airport_risk, origin, destination, month,
                                           delay_stats, metrics_df, ml_models)
                st.session_state["last_quote"] = q
                st.session_state["flat_price"] = flat_price
                st.session_state["quote_generated"] = True
                st.rerun()

    if quote_ready and "last_quote" in st.session_state:
        q = st.session_state["last_quote"]
        origin = q["origin"]
        destination = q["destination"]
        month = q["month"]
        flat_price = st.session_state.get("flat_price", 20.0)

        tb1, tb2, tb3 = st.columns([1, 2, 1])
        with tb1:
            if st.button("← Change Route", use_container_width=True):
                st.session_state.pop("quote_generated", None)
                st.session_state.pop("last_quote", None)
                st.rerun()
        with tb2:
            flat_price = st.number_input(
                "Flat insurance ($)", min_value=5.0, max_value=100.0,
                value=flat_price, step=1.0, key="flat_adj",
                label_visibility="collapsed",
                help="Adjust the flat insurance price to compare against")
            st.session_state["flat_price"] = flat_price

        st.markdown(
            f'<div class="route-bar">{origin}'
            f'<span class="dash-line"></span><span class="plane-icon">✈</span>'
            f'<span class="dash-line"></span>{destination}'
            f'<span style="margin-left:1rem;font-size:0.85rem;opacity:0.55">{MONTH_NAMES[month]}</span>'
            f'</div>', unsafe_allow_html=True)

        risk_price = q["final_premium"]
        gap = flat_price - risk_price
        pct = np.searchsorted(risk_distribution, q["triprisk"], side="right") / len(risk_distribution) * 100
        pct = min(pct, 99.9)

        if gap > 3.0:
            st.success(f"### Flat insurance overcharges this trip\n"
                       f"You'd pay \\${flat_price:.0f} for a trip that only warrants "
                       f"**\\${risk_price:.2f}** based on actual route risk.")
        elif gap < -3.0:
            st.error(f"### Flat insurance undercovers this trip\n"
                     f"A \\${flat_price:.0f} policy doesn't reflect the real risk here. "
                     f"Fair price based on actual data: **\\${risk_price:.2f}**.")
        else:
            st.info(f"### Flat insurance roughly matches risk\n"
                    f"For this route, \\${flat_price:.0f} flat is close to the "
                    f"risk-based price of **\\${risk_price:.2f}**.")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Fair Insurance Price", f"${q['final_premium']:.2f}",
                   delta=f"{q['premium_pct_of_ticket']}% of ticket", delta_color="off")

        is_live = q.get("ticket_source") == "amadeus_live"
        if is_live:
            ticket_label, ticket_delta = "Ticket Price (live)", "via Amadeus GDS"
        else:
            sn = (q.get("ticket_season") or "").title()
            ticket_label = f"Ticket Price ({sn})" if sn else "Ticket Price (est)"
            sm = q.get("ticket_season_mult", 1.0)
            ticket_delta = f"{q['route_distance']:.0f} mi"
            if sm > 1.0:
                ticket_delta += f" · +{(sm-1)*100:.0f}% seasonal"
            elif sm < 1.0:
                ticket_delta += f" · {(sm-1)*100:.0f}% seasonal"
        c2.metric(ticket_label, f"${q['ticket_price']:.2f}", delta=ticket_delta, delta_color="off")
        c3.metric("Disruption Chance", f"{q['p_claim_final']:.1%}",
                   delta=f"{q['season'].title()} season", delta_color="off")

        ari = q["triprisk"] * 100
        ari_color = "#2ecc71" if ari < 30 else "#f39c12" if ari < 60 else "#e74c3c"
        comp = q["components"]
        w = q["weights"]
        c4.markdown(f"""
<div style="cursor:help" title="Airport Traffic: {comp['airport_traffic']:.0%} · Route Congestion: {comp['route_congestion']:.0%} · Weather: {comp['weather']:.0%} · Historical Delay: {comp['historical_delay']:.0%} · Mechanical: {comp['mechanical']:.0%}">
<p style="font-size:0.85rem;margin-bottom:4px;color:#888">Trip Risk Score</p>
<p style="font-size:2.2rem;font-weight:700;color:{ari_color};margin:0;line-height:1">{ari:.1f}</p>
<p style="font-size:0.75rem;color:#888;margin-top:2px">out of 100 · hover for details</p>
</div>""", unsafe_allow_html=True)

        if q["bounds_applied"] == "floor":
            st.caption(f"_Premium floor (\\$7) applied. Technical price: \\${q['technical_premium']:.2f}_")

        st.divider()
        col_flat, col_pct = st.columns(2)

        with col_flat:
            with st.container(border=True):
                st.markdown("#### The Flat Pricing Problem")
                st.markdown("Flat insurance charges **everyone the same price** regardless of route, season, or airport risk.")
                fp1, fp2 = st.columns(2)
                fp1.metric("Flat Price", f"${flat_price:.2f}")
                fp2.metric("Risk-Based Price", f"${risk_price:.2f}")

                if pct > 55:
                    pct_reframe = f"AeroRisk shows it's in the **{pct:.0f}th percentile** — far from average."
                elif pct < 40:
                    pct_reframe = f"AeroRisk shows it's only the **{pct:.0f}th percentile** — safer than most."
                else:
                    pct_reframe = f"AeroRisk places it at the **{pct:.0f}th percentile** — roughly in line."

                if gap > 0:
                    st.success(f"**Safer than average** — you'd overpay by **\\${gap:.2f}** "
                               f"({abs(gap)/flat_price*100:.0f}% more than fair). {pct_reframe}")
                elif gap < -0.50:
                    st.error(f"**Riskier than average** — flat insurance underprices by "
                             f"**\\${abs(gap):.2f}** ({abs(gap)/risk_price*100:.0f}%). {pct_reframe}")
                else:
                    st.info(f"**Close to average** — flat price is roughly fair. {pct_reframe}")

        with col_pct:
            with st.container(border=True):
                st.markdown("#### How This Trip Compares")
                st.markdown(f"**Riskier than {pct:.0f}%** of all US flights.  \n"
                            f"({100-pct:.0f}% of trips are riskier.)")
                gc = "#2ecc71" if pct < 50 else "#f39c12" if pct < 80 else "#e74c3c"
                fig_g = go.Figure(go.Indicator(
                    mode="gauge+number", value=pct,
                    number={"suffix": "th", "font": {"size": 36}},
                    gauge={"axis": {"range": [0, 100]}, "bar": {"color": gc},
                           "steps": [{"range": [0,50], "color": "#eafaf1"},
                                     {"range": [50,80], "color": "#fef9e7"},
                                     {"range": [80,100], "color": "#fdedec"}]}))
                fig_g.update_layout(height=200, margin=dict(t=20, b=10, l=30, r=30))
                st.plotly_chart(fig_g, use_container_width=True)

        st.divider()
        driver_info = {
            "weather": {"weighted": comp["weather"]*w["weather"], "raw": comp["weather"],
                "high": f"**{MONTH_NAMES[month]} weather volatility** at {origin}/{destination} — storms, snow, or wind increase risk",
                "low": f"**Mild seasonal weather** in {MONTH_NAMES[month]} — low storm/snow risk"},
            "route_congestion": {"weighted": comp["route_congestion"]*w["route_congestion"], "raw": comp["route_congestion"],
                "high": f"**High hub congestion** — delays at {origin} or {destination} cascade across connecting routes",
                "low": f"**Low route congestion** — {origin}→{destination} isn't a heavily contested corridor"},
            "historical_delay": {"weighted": comp["historical_delay"]*w["historical_delay"], "raw": comp["historical_delay"],
                "high": "**Above-average historical delays** — BTS data shows more frequent severe delays",
                "low": "**Solid on-time history** — this route performs better than most"},
            "airport_traffic": {"weighted": comp["airport_traffic"]*w["airport_traffic"], "raw": comp["airport_traffic"],
                "high": f"**Heavy airport traffic** — {origin} and/or {destination} handle high volumes",
                "low": "**Manageable traffic volume** — neither airport is severely overloaded"},
            "mechanical": {"weighted": comp["mechanical"]*w["mechanical"], "raw": comp["mechanical"],
                "high": "**Elevated mechanical/carrier delay risk** — higher operational delays on this route",
                "low": "**Normal mechanical/carrier risk** — nothing unusual"},
        }
        sorted_drivers = sorted(driver_info.items(), key=lambda x: x[1]["weighted"], reverse=True)
        top2 = sorted_drivers[:2]

        with st.container(border=True):
            st.markdown("#### Why does this matter for YOUR trip?")
            if pct > 55:
                st.markdown(f"**{origin} → {destination} in {MONTH_NAMES[month]}** — riskier than {pct:.0f}% of US flights:")
            elif pct < 40:
                st.markdown(f"**{origin} → {destination} in {MONTH_NAMES[month]}** — safer than average ({pct:.0f}th percentile):")
            else:
                st.markdown(f"**{origin} → {destination} in {MONTH_NAMES[month]}** — near average risk ({pct:.0f}th percentile):")
            for key, info in top2:
                st.markdown(f"- {info['high'] if info['raw'] > 0.4 else info['low']}")
            st.markdown("**Flat insurance ignores all of this** — it charges the same regardless.")

        with st.container(border=True):
            st.markdown("#### Risk Breakdown")
            comp = q["components"]; w = q["weights"]
            labels = ["Airport Traffic", "Route Congestion", "Weather", "Historical Delay", "Mechanical"]
            vals = [comp["airport_traffic"], comp["route_congestion"], comp["weather"], comp["historical_delay"], comp["mechanical"]]
            wts = [w["airport_traffic"], w["route_congestion"], w["weather"], w["historical_delay"], w["mechanical"]]
            wtd = [v*ww for v, ww in zip(vals, wts)]
            clrs = ["#4C78A8", "#F58518", "#E45756", "#72B7B2", "#9D755D"]
            fig_r = go.Figure()
            fig_r.add_trace(go.Bar(x=labels, y=vals, name="Raw Score", marker_color=clrs, opacity=0.4,
                                   text=[f"{v:.2f}" for v in vals], textposition="outside"))
            fig_r.add_trace(go.Bar(x=labels, y=wtd, name="Weighted", marker_color=clrs,
                                   text=[f"{v:.3f}" for v in wtd], textposition="outside"))
            fig_r.update_layout(barmode="overlay", height=320, yaxis_range=[0,1],
                                legend=dict(orientation="h", y=1.1), margin=dict(t=35, b=25))
            st.plotly_chart(fig_r, use_container_width=True)
            mx = wtd.index(max(wtd))
            st.caption(f"Biggest driver: **{labels[mx]}** ({wtd[mx]:.3f})")

        _bx1, _bx2, _bx3 = st.columns(3)

        with _bx1:
            with st.container(border=True):
                st.markdown("#### If You're Disrupted")
                p = q["payout_scenarios"]
                st.metric("3-6 hr Delay", f"${p['delay_3hr']['payout']:.0f}")
                st.caption("Meals + incidentals")
                st.metric("Overnight Delay", f"${p['delay_overnight']['payout']:.0f}")
                st.caption("Meals + hotel")
                st.metric("Cancellation", f"${p['cancellation']['payout']:.0f}")
                st.caption("Meals + rebooking")
                st.metric("Cancel + Overnight", f"${p['cancel_overnight']['payout']:.0f}")
                st.caption("Full coverage")

        with _bx2:
            with st.container(border=True):
                st.markdown("#### How We Price It")
                ld = q["loadings"]
                _total_loadings = ld['lae'] + ld['risk_load'] + ld['cat_load'] + ld['reinsurance']
                st.metric("P(Claimable Event)", f"{q['p_claim_final']:.2%}")
                st.metric("Avg Payout per Claim", f"${q['expected_payout']:.2f}")
                st.metric("Expected Loss", f"${q['expected_loss']:.2f}")
                st.metric("+ Loadings (LAE, risk, cat)", f"${_total_loadings:.2f}")
                st.divider()
                st.metric("Final Premium", f"${q['final_premium']:.2f}")

        with _bx3:
            wd = q["weather_data"]
            if wd.get("live"):
                with st.container(border=True):
                    st.markdown("#### Weather Impact")
                    o_wx, d_wx = wd["origin_weather"], wd["destination_weather"]
                    st.metric(f"{origin} Weather Risk", f"{o_wx['risk']['risk_score']:.3f}")
                    if o_wx["monthly"]:
                        md = o_wx["monthly"]
                        st.caption(f"{md['avg_temp']}°C · {md['total_snowfall_cm']}cm snow · {md['severe_weather_days']} severe days")
                    st.metric(f"{destination} Weather Risk", f"{d_wx['risk']['risk_score']:.3f}")
                    if d_wx["monthly"]:
                        md = d_wx["monthly"]
                        st.caption(f"{md['avg_temp']}°C · {md['total_snowfall_cm']}cm snow · {md['severe_weather_days']} severe days")
                    st.divider()
                    st.metric("Combined Weather Risk", f"{wd['combined_risk']:.3f}")
            else:
                with st.container(border=True):
                    st.markdown("#### Actuarial Details")
                    st.metric("Severe Delay (>3hr)", f"{q['p_severe_delay']:.2%}")
                    st.metric("Cancellation Rate", f"{q['p_cancel']:.2%}")
                    st.metric("Expected Delay", f"{q['expected_delay_min']:.0f} min")
                    st.metric("Payout per Claim", f"${q['expected_payout']:.2f}")

elif page == "What-If Simulator":

    st.markdown("## What Happens When Things Go Wrong?")
    st.caption("Flat insurance assumes average risk. AeroRisk shows where that breaks — especially under stress.")

    col_ctrl, col_viz = st.columns([1, 2])

    with col_ctrl:
        with st.container(border=True):
            default_origin = airports.index("JFK") if "JFK" in airports else 0
            default_dest = airports.index("LAX") if "LAX" in airports else 1
            sim_origin = st.selectbox("Origin", airports, index=default_origin, key="sim_origin")
            sim_dest = st.selectbox("Destination", airports, index=default_dest, key="sim_dest")
            sim_month_name = st.selectbox("Month", MONTH_NAMES[1:], index=0, key="sim_month")
            sim_month = MONTH_NAMES.index(sim_month_name)

            if sim_origin == sim_dest:
                st.error("Origin and destination must be different.")
                st.stop()

        with st.container(border=True):
            st.markdown("#### Simulate a Shock")
            congestion_on = st.toggle("Major hub congestion", value=False)
            congestion_mult = st.slider("Congestion severity", 1.0, 3.0, 2.0, 0.1, disabled=not congestion_on)
            weather_on = st.toggle("Worse-than-normal weather", value=False)
            weather_mult = st.slider("Weather severity", 1.0, 2.5, 1.5, 0.1, disabled=not weather_on)
            run_sim = st.button("Run Simulation", type="primary", use_container_width=True)

        st.caption("**Note:** Flat insurance does NOT adjust for any of these scenarios.")

    with col_viz:
        if run_sim:
            with st.spinner("Computing baseline + scenarios..."):
                baseline = explain_trip_quote(G, airport_risk, sim_origin, sim_dest, sim_month,
                                              delay_stats, metrics_df, ml_models)
                cached_weather = baseline["weather_data"]
                scenarios = {}
                if congestion_on:
                    scenarios["Congestion Spike"] = explain_trip_quote(
                        G, airport_risk, sim_origin, sim_dest, sim_month,
                        delay_stats, metrics_df, ml_models,
                        congestion_overrides={sim_origin: congestion_mult},
                        weather_data_override=cached_weather)
                if weather_on:
                    scenarios["Severe Weather"] = explain_trip_quote(
                        G, airport_risk, sim_origin, sim_dest, sim_month,
                        delay_stats, metrics_df, ml_models,
                        weather_multiplier=weather_mult,
                        weather_data_override=cached_weather)
            st.session_state["sim_baseline"] = baseline
            st.session_state["sim_scenarios"] = scenarios

        if "sim_baseline" in st.session_state:
            baseline = st.session_state["sim_baseline"]
            scenarios = st.session_state.get("sim_scenarios", {})

            st.markdown(f"### {baseline['origin']} → {baseline['destination']} in {MONTH_NAMES[baseline['month']]}")

            with st.container(border=True):
                st.markdown("**Normal Conditions**")
                m1, m2, m3 = st.columns(3)
                m1.metric("Trip Risk Score", f"{baseline['triprisk']*100:.1f} / 100")
                m2.metric("Disruption Chance", f"{baseline['p_claim_final']:.1%}")
                m3.metric("Fair Price", f"${baseline['final_premium']:.2f}")

            if scenarios:
                for sn, sq in scenarios.items():
                    td = sq["triprisk"] - baseline["triprisk"]
                    pd_ = sq["p_claim_final"] - baseline["p_claim_final"]
                    prd = sq["final_premium"] - baseline["final_premium"]
                    ppc = (prd / baseline["final_premium"] * 100) if baseline["final_premium"] > 0 else 0

                    with st.container(border=True):
                        if "Congestion" in sn:
                            st.markdown(f"**After: {congestion_mult:.1f}x Hub Congestion at {sim_origin}**")
                        else:
                            st.markdown(f"**After: {weather_mult:.1f}x Weather Severity**")

                        s1, s2, s3 = st.columns(3)
                        s1.metric("Trip Risk", f"{sq['triprisk']*100:.1f}", delta=f"{td*100:+.1f} pts", delta_color="inverse")
                        s2.metric("Disruption", f"{sq['p_claim_final']:.1%}", delta=f"{pd_:+.2%}", delta_color="inverse")
                        s3.metric("Fair Price", f"${sq['final_premium']:.2f}",
                                  delta=f"\\${prd:+.2f} ({ppc:+.1f}%)", delta_color="inverse")

                        if ppc > 0:
                            st.info(f"Fair pricing increases by **{ppc:.1f}%** (+\\${prd:.2f}). "
                                    f"**Flat insurance does not adjust at all.**")

                    ck = ["airport_traffic", "route_congestion", "weather", "historical_delay", "mechanical"]
                    cn = ["Airport Traffic", "Route Congestion", "Weather", "Historical Delay", "Mechanical"]
                    bv = [baseline["components"][k] for k in ck]
                    av = [sq["components"][k] for k in ck]
                    fig_c = go.Figure()
                    fig_c.add_trace(go.Bar(x=cn, y=bv, name="Normal", marker_color="#4C78A8", opacity=0.6))
                    fig_c.add_trace(go.Bar(x=cn, y=av, name="After Shock", marker_color="#E45756"))
                    fig_c.update_layout(barmode="group", height=280, yaxis_range=[0,1.1], margin=dict(t=20, b=25))
                    st.plotly_chart(fig_c, use_container_width=True)
            else:
                st.info("Toggle a shock scenario on the left and click **Run Simulation**.")

elif page == "Systemic Risk Dashboard":

    st.markdown("## Why Do Some Airports Break the System?")
    st.caption("A small number of hub airports amplify disruption across the entire network — "
               "flat insurance pricing ignores this completely.")

    top_airports = airport_risk.sort_values(ascending=False).head(10)
    hub_rows = []
    for code, risk in top_airports.items():
        row = {"Airport": code, "Risk": round(risk, 4)}
        if delay_stats and code in delay_stats["airport_stats"].index:
            s = delay_stats["airport_stats"].loc[code]
            row["Avg Delay"] = round(s.get("avg_dep_delay", 0), 1)
            row["Cancel %"] = round(s.get("cancel_rate", 0) * 100, 2)
            row["Flights"] = int(s.get("total_flights", 0))
        hub_rows.append(row)
    hub_df = pd.DataFrame(hub_rows)

    rr = pipe["route_risk_df"].sort_values("route_risk", ascending=False).head(10)
    rr_rows = [{"Route": f"{r['src']}→{r['dst']}", "Risk": round(r["route_risk"], 4),
                 "Airlines": len(r.get("airlines", set()))} for _, r in rr.iterrows()]
    route_df = pd.DataFrame(rr_rows)

    scatter_rows = []
    if delay_stats:
        for code in metrics_df.index:
            if code in delay_stats["airport_stats"].index:
                mr = metrics_df.loc[code]
                dr = delay_stats["airport_stats"].loc[code]
                scatter_rows.append({
                    "airport": code,
                    "betweenness": mr["betweenness_centrality"],
                    "degree": mr["degree_centrality"],
                    "delay": dr.get("avg_dep_delay", 0),
                    "cancel": dr.get("cancel_rate", 0) * 100,
                    "flights": dr.get("total_flights", 0),
                    "risk": airport_risk.get(code, 0),
                })
    sdf = pd.DataFrame(scatter_rows) if scatter_rows else pd.DataFrame()

    with st.container(border=True):
        st.markdown("#### Riskiest Airports & Routes")
        ch1, ch2 = st.columns(2)
        with ch1:
            fig_h = go.Figure(go.Bar(
                x=hub_df["Airport"], y=hub_df["Risk"],
                marker_color=px.colors.sequential.OrRd[2:],
                text=[f"{r:.3f}" for r in hub_df["Risk"]], textposition="outside"))
            fig_h.update_layout(height=280, margin=dict(t=8, b=30, l=30, r=10),
                                yaxis_title="Network Risk", xaxis_tickangle=-45,
                                title=dict(text="Top 10 Airports", font=dict(size=12)))
            st.plotly_chart(fig_h, use_container_width=True)
        with ch2:
            fig_rr = go.Figure(go.Bar(
                x=route_df["Route"], y=route_df["Risk"],
                marker_color=px.colors.sequential.Reds[2:],
                text=[f"{r:.3f}" for r in route_df["Risk"]], textposition="outside"))
            fig_rr.update_layout(height=280, margin=dict(t=8, b=30, l=30, r=10),
                                 yaxis_title="Route Risk", xaxis_tickangle=-45,
                                 title=dict(text="Top 10 Routes", font=dict(size=12)))
            st.plotly_chart(fig_rr, use_container_width=True)

    if not sdf.empty:
        sc1, sc2 = st.columns(2)
        with sc1:
            with st.container(border=True):
                st.markdown("#### Network Centrality vs Delay")
                st.caption("Upper-right = central AND delay-prone. Bubble size = flight volume.")
                fig_s = px.scatter(sdf, x="betweenness", y="delay", size="flights", color="cancel",
                                   hover_name="airport", color_continuous_scale="YlOrRd",
                                   labels={"betweenness": "Network Centrality", "delay": "Avg Delay (min)",
                                           "cancel": "Cancel %", "flights": "Flights"})
                fig_s.update_layout(height=360, margin=dict(t=10, b=25, l=30, r=10))
                st.plotly_chart(fig_s, use_container_width=True)

        with sc2:
            with st.container(border=True):
                st.markdown("#### Delay vs Cancellation")
                st.caption("Color = network risk score. Size = flight volume.")
                fig_dc = px.scatter(sdf, x="delay", y="cancel", size="flights", hover_name="airport",
                                    color="risk", color_continuous_scale="Viridis",
                                    labels={"delay": "Avg Delay (min)", "cancel": "Cancel %", "risk": "Risk"})
                fig_dc.update_layout(height=360, margin=dict(t=10, b=25, l=30, r=10))
                st.plotly_chart(fig_dc, use_container_width=True)

    with st.container(border=True):
        st.markdown("#### Risk Distribution Across All Airports")
        rd1, rd2 = st.columns([2, 1])
        with rd1:
            fig_hi = go.Figure(go.Histogram(
                x=[airport_risk.get(c, 0) for c in metrics_df.index], nbinsx=40,
                marker_color="#4C78A8", opacity=0.85))
            fig_hi.update_layout(height=240, margin=dict(t=10, b=30, l=30, r=10),
                                 xaxis_title="Network Risk Score", yaxis_title="Number of Airports")
            st.plotly_chart(fig_hi, use_container_width=True)
        with rd2:
            _all_risks = [airport_risk.get(c, 0) for c in metrics_df.index]
            st.metric("Total Airports", f"{len(_all_risks)}")
            st.metric("Median Risk", f"{np.median(_all_risks):.4f}")
            st.metric("95th Percentile", f"{np.percentile(_all_risks, 95):.4f}")
            st.metric("Max Risk", f"{max(_all_risks):.4f}")

    with st.container(border=True):
        st.markdown("#### Explore Any Airport")
        ex1, ex2 = st.columns([1, 2])
        with ex1:
            sel = st.selectbox("Select airport", airports[:50])
        if sel in metrics_df.index:
            mr = metrics_df.loc[sel]
            ar = airport_risk.get(sel, 0)
            betw = mr["betweenness_centrality"]
            deg = mr["degree_centrality"]
            dl, cn, fl = 0.0, 0.0, 0
            if delay_stats and sel in delay_stats["airport_stats"].index:
                d = delay_stats["airport_stats"].loc[sel]
                dl, cn = d.get("avg_dep_delay", 0), d.get("cancel_rate", 0) * 100
                fl = int(d.get("total_flights", 0))

            with ex1:
                st.metric("Network Risk", f"{ar:.4f}")
                st.metric("Avg Delay", f"{dl:.0f} min")
                st.metric("Cancel Rate", f"{cn:.1f}%")
                st.metric("Annual Flights", f"{fl:,}")

            with ex2:
                _mb = sdf["betweenness"].max() if not sdf.empty else 0.1
                _md = sdf["degree"].max() if not sdf.empty else 0.1
                _mdl = sdf["delay"].max() if not sdf.empty else 30
                _mc = sdf["cancel"].max() if not sdf.empty else 5
                rv = [min(betw/_mb, 1) if _mb > 0 else 0, min(deg/_md, 1) if _md > 0 else 0,
                      min(dl/_mdl, 1) if _mdl > 0 else 0, min(cn/_mc, 1) if _mc > 0 else 0,
                      min(ar / (airport_risk.max() or 1), 1)]
                rc = ["Betweenness", "Degree", "Avg Delay", "Cancel Rate", "Network Risk"]
                fig_rd = go.Figure(go.Scatterpolar(
                    r=rv + [rv[0]], theta=rc + [rc[0]], fill="toself",
                    fillcolor="rgba(78,130,220,0.2)", line=dict(color="#4C78A8", width=2)))
                fig_rd.update_layout(
                    polar=dict(radialaxis=dict(visible=True, range=[0, 1], showticklabels=False)),
                    showlegend=False, height=320, margin=dict(t=25, b=25, l=50, r=50),
                    title=dict(text=f"{sel} Risk Profile", font=dict(size=13)))
                st.plotly_chart(fig_rd, use_container_width=True)
