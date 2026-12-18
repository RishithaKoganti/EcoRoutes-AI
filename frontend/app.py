"""Streamlit dashboard.  Run:  streamlit run frontend/app.py"""
import os

import altair as alt
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

from maps import route_map

API = os.getenv("ECOROUTE_API", "http://127.0.0.1:8000")

st.set_page_config(page_title="EcoRoute", page_icon="🚚", layout="wide")
st.markdown("""<style>
.hero {padding: 1.4rem 1.8rem; border-radius: 16px; color: #fff; margin-bottom: 1rem;
  background: linear-gradient(120deg,#064e3b,#047857,#0e7490,#064e3b); background-size: 300% 300%;
  animation: flow 12s ease infinite;}
.hero h1 {margin: 0; color: #fff; font-size: 2rem; padding: 0;}
.hero p {margin: .3rem 0 0; opacity: .9;}
@keyframes flow {0%{background-position:0% 50%} 50%{background-position:100% 50%} 100%{background-position:0% 50%}}
[data-testid="stMetric"] {border: 1px solid rgba(16,185,129,.35); border-radius: 12px; padding: .8rem 1rem;
  animation: rise .6s ease both;}
@keyframes rise {from {opacity:0; transform: translateY(12px)} to {opacity:1; transform:none}}
</style>
<div class="hero"><h1>🚚 EcoRoute</h1>
<p>Demand forecasting and low-emission delivery routing</p></div>""", unsafe_allow_html=True)


def call(method, path, **kwargs):
    try:
        r = requests.request(method, API + path, timeout=600, **kwargs)
    except requests.ConnectionError:
        st.error(f"Cannot reach the API at {API}. Start it with: `uvicorn backend.main:app`")
        st.stop()
    if not r.ok:
        try:
            detail = r.json().get("detail")
        except ValueError:
            detail = r.text
        st.error(f"API error: {detail}")
        st.stop()
    return r.json()


info = call("GET", "/districts")
if info["source"] == "demo":
    st.warning("**Demo mode: synthetic data.** Copy the Olist CSV files into `data/olist/` and restart "
               "the API to get real results. Do not present demo numbers as findings.")

with st.sidebar:
    st.header("Settings")
    district = st.selectbox("District (state)", [d["code"] for d in info["districts"]])
    n_customers = st.slider("Customers to serve", 10, 100, 60)
    stops = st.slider("Vehicle capacity (average stops)", 4, 25, 12)
    with st.expander("Optimiser"):
        pop = st.slider("Population", 20, 200, 80, 10)
        gens = st.slider("Generations", 10, 400, 120, 10)
        mut = st.slider("Mutation probability", 0.0, 0.3, 0.2, 0.05)
        seed = st.number_input("Random seed", 0, 9999, 0)
    run = st.button("Optimise routes", type="primary", width="stretch")

params = dict(district=district, n_customers=n_customers, stops_per_route=stops,
              pop_size=pop, generations=gens, mutpb=mut)
if run:
    with st.spinner("Forecasting demand and optimising routes..."):
        st.session_state.result = call("POST", "/optimize", json={**params, "seed": int(seed)})
        st.session_state.params = params
        st.session_state.pop("bench", None)

tab_routes, tab_compare, tab_forecast, tab_about = st.tabs(
    ["🗺️ Live routes", "📊 Comparison", "📈 Forecast", "ℹ️ Method"])
res = st.session_state.get("result")

with tab_routes:
    if not res:
        st.info("Choose settings on the left and press **Optimise routes**.")
    else:
        if st.session_state.params != params:
            st.caption("Settings changed. Press Optimise routes to update.")
        c1, c2, c3 = st.columns([2, 1, 1])
        options = list(res["solutions"]) + [f"Baseline: {b}" for b in res["baselines"]]
        choice = c1.selectbox("Route plan", options)
        dark = c2.toggle("Dark map")
        trucks = c3.toggle("Moving vehicles", value=True)
        plan = (res["baselines"][choice.split(": ", 1)[1]] if choice.startswith("Baseline")
                else res["solutions"][choice])
        base = res["baselines"]["Nearest neighbour"]
        cols = st.columns(4)
        for col, (label, key, fmt) in zip(cols, [("Distance (km)", "distance_km", "{:.1f}"),
                                                 ("Cost", "cost", "{:.1f}"),
                                                 ("CO₂ (kg)", "co2_kg", "{:.1f}"),
                                                 ("Vehicle trips", "vehicles", "{:.0f}")]):
            col.metric(label, fmt.format(plan[key]),
                       f"{(plan[key] - base[key]) / base[key] * 100:+.1f}% vs nearest neighbour",
                       delta_color="inverse")
        st.caption(f"{res['district']}, week of {res['week']}, {len(res['customers'])} customers, "
                   f"capacity {res['capacity']:.1f} kg. Lines show straight-line legs, not roads.")
        components.html(route_map(res, plan["routes"], dark, trucks).get_root().render(), height=580)
        manifest = pd.DataFrame([
            {"vehicle": v, "stop": s, "lat": res["customers"][c]["lat"],
             "lng": res["customers"][c]["lng"], "parcel_kg": round(res["customers"][c]["demand_kg"], 2)}
            for v, r in enumerate(plan["routes"], 1) for s, c in enumerate(r["stops"], 1)])
        st.download_button("⬇️ Download driver sheet (CSV)", manifest.to_csv(index=False),
                           f"driver_sheet_{res['district']}.csv", "text/csv")

with tab_compare:
    if not res:
        st.info("Run the optimiser first.")
    else:
        rows = [{"method": f"Hybrid NSGA-II ({k.lower()})", **v} for k, v in res["solutions"].items()]
        rows += [{"method": k, **v} for k, v in res["baselines"].items()]
        table = pd.DataFrame(rows).drop(columns="routes")
        st.dataframe(table.round(1), hide_index=True, width="stretch")
        st.altair_chart(alt.Chart(table).mark_bar().encode(
            x=alt.X("co2_kg:Q", title="CO₂ (kg)"), y=alt.Y("method:N", sort="x", title=None, axis=alt.Axis(labelLimit=260)),
            color=alt.value("#059669"), tooltip=["method", "co2_kg", "cost"]),
            width="stretch")
        left, right = st.columns(2)
        left.subheader("Pareto front")
        left.altair_chart(alt.Chart(pd.DataFrame(res["pareto"])).mark_circle(size=110).encode(
            x=alt.X("cost:Q", scale=alt.Scale(zero=False)),
            y=alt.Y("co2_kg:Q", title="CO₂ (kg)", scale=alt.Scale(zero=False))), width="stretch")
        left.caption("Few points are normal: shorter routes usually also emit less.")
        right.subheader("Convergence (before 2-opt)")
        right.line_chart(pd.DataFrame(res["history"]).set_index("generation")[["best_co2"]])

        st.subheader("Stability test")
        runs = st.slider("Independent runs", 2, 15, 5)
        if st.button("Run stability test"):
            with st.spinner("Running repeated optimisation..."):
                st.session_state.bench = call("POST", "/benchmark",
                                              json={**st.session_state.params, "runs": runs})
        if "bench" in st.session_state:
            b = st.session_state.bench
            st.write(f"Best CO₂ over {b['runs']} seeds: **{b['co2_mean']:.1f} ± {b['co2_std']:.2f} kg**")
            st.dataframe(pd.DataFrame(b["comparison"]).round(1), hide_index=True, width="stretch")

with tab_forecast:
    if st.toggle("Show forecast for the selected district (first run takes a little while)"):
        with st.spinner("Training models..."):
            f = call("GET", f"/forecast/{district}")
        a, b = st.columns(2)
        a.metric("Selected model", f["selected_model"])
        b.metric("Beats naive on test weeks", "Yes" if f["beats_naive"] else "No")
        hist = pd.DataFrame(f["history"]).assign(series="Actual").rename(columns={"orders": "value"})
        pred = pd.DataFrame({"week": f["forecast"]["week"], "value": f["forecast"]["predicted"],
                             "series": "Forecast"})
        st.altair_chart(alt.Chart(pd.concat([hist, pred])).mark_line(point=True).encode(
            x="week:T", y=alt.Y("value:Q", title="Order lines per week"), color="series:N"),
            width="stretch")
        st.dataframe(pd.DataFrame(f["models"]).round(2), hide_index=True, width="stretch")
        st.caption("The model is chosen by validation_mae only. The other columns are test scores.")
    if res:
        p = res["fleet_plan"]
        st.subheader("Fleet planning from the forecast")
        x, y = st.columns(2)
        x.metric(f"Vehicle loads to book ({p['week']})", p["vehicle_loads_forecast"])
        y.metric("Loads actually needed", p["vehicle_loads_actual"])
        st.caption("Whole-district estimate by weight. Route maps serve only the sampled customers.")

with tab_about:
    st.markdown("""
**Pipeline:** Olist data → weekly demand forecast → delivery instance → hybrid NSGA-II → animated map.

- **Forecasting:** train / validation / test split; the model is picked on validation.
- **Routing:** capacitated VRP minimising cost and CO₂; seeded with Clarke-Wright and nearest neighbour, polished with 2-opt.
- **Fair comparison:** every method serves the same customers with the same capacity.
- **Limits:** straight-line distances, one depot (median seller location), assumed fuel constants, no time windows.
""")
