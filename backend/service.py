"""Joins data, forecasting and routing into the operations the API exposes."""
import math

import numpy as np

from .data import load_data
from .forecasting import forecast_district, weekly_series
from .routing import (arrival_order_routes, distance_matrix, nearest_neighbour_routes,
                      nsga2, plan_stats, route_stats, savings_routes)

BASELINES = {"Arrival order": arrival_order_routes,
             "Nearest neighbour": nearest_neighbour_routes,
             "Clarke-Wright savings": savings_routes}


def districts(top: int = 5):
    df, source = load_data()
    counts = df.groupby("state").order_id.nunique().sort_values(ascending=False).head(top)
    return {"source": source,
            "districts": [{"code": k, "orders": int(v)} for k, v in counts.items()]}


def build_instance(district: str, n_customers: int, stops_per_route: int) -> dict:
    """Delivery problem for the latest complete week of a district."""
    df, source = load_data()
    d = df[df.state == district]
    if d.empty:
        raise ValueError(f"Unknown district '{district}'.")
    week = weekly_series(d).index[-1]
    period = d[(d.timestamp >= week) & (d.timestamp < week + np.timedelta64(7, "D"))]
    cust = period.sort_values("timestamp").groupby("customer_id", sort=False).agg(
        lat=("cust_lat", "first"), lng=("cust_lng", "first"), demand=("weight_kg", "sum"))
    if len(cust) < 10:
        raise ValueError(f"{district}: only {len(cust)} customers in the latest week (need 10).")
    if len(cust) > n_customers:
        keep = np.sort(np.random.default_rng(42).choice(len(cust), n_customers, replace=False))
        cust = cust.iloc[keep]

    depot = (float(period.seller_lat.median()), float(period.seller_lng.median()))
    demand = cust.demand.to_numpy()
    # A vehicle must be able to carry the heaviest single order.
    capacity = float(max(demand.mean() * stops_per_route, demand.max()))
    coords = [depot] + list(zip(cust.lat, cust.lng))
    return {"district": district, "source": source, "week": str(week.date()), "depot": depot,
            "customers": [{"lat": float(a), "lng": float(b), "demand_kg": float(q)}
                          for a, b, q in zip(cust.lat, cust.lng, demand)],
            "demand": demand, "capacity": capacity, "dist": distance_matrix(coords),
            "kg_per_line": float(d[d.timestamp < week].weight_kg.mean())}


def fleet_plan(district: str, capacity: float, kg_per_line: float) -> dict:
    """How many vehicle loads the forecast says to book for the last test week."""
    f = forecast_district(district)
    predicted, actual = f["forecast"]["predicted"][-1], f["forecast"]["actual"][-1]
    loads = lambda lines: math.ceil(lines * kg_per_line / capacity)
    return {"model": f["selected_model"], "week": f["forecast"]["week"][-1],
            "predicted_order_lines": predicted, "actual_order_lines": actual,
            "vehicle_loads_forecast": loads(predicted), "vehicle_loads_actual": loads(actual)}


def _public(inst: dict) -> dict:
    return {k: inst[k] for k in ("district", "source", "week", "depot", "customers", "capacity")}


def _detail(routes, inst):
    out = []
    for r in routes:
        km, co2 = route_stats(r, inst["demand"], inst["dist"], inst["capacity"])
        out.append({"stops": [int(c) for c in r], "distance_km": km, "co2_kg": co2,
                    "load_kg": float(sum(inst["demand"][c] for c in r))})
    return out


def optimize(district, n_customers=60, stops_per_route=12, pop_size=80, generations=120,
             mutpb=0.2, seed=0) -> dict:
    inst = build_instance(district, n_customers, stops_per_route)
    args = (inst["demand"], inst["dist"], inst["capacity"])
    front, history = nsga2(*args, pop_size=pop_size, generations=generations, mutpb=mutpb, seed=seed)

    baselines = {}
    for name, fn in BASELINES.items():
        routes = fn(*args)
        baselines[name] = {**plan_stats(routes, *args), "routes": _detail(routes, inst)}

    lo = {k: min(s[k] for s in front) for k in ("cost", "co2_kg")}
    hi = {k: max(s[k] for s in front) for k in ("cost", "co2_kg")}
    balance = lambda s: sum((s[k] - lo[k]) / ((hi[k] - lo[k]) or 1) for k in lo)
    picks = {"Cheapest": min(front, key=lambda s: s["cost"]),
             "Greenest": min(front, key=lambda s: s["co2_kg"]),
             "Balanced": min(front, key=balance)}
    return {**_public(inst),
            "solutions": {k: {**v, "routes": _detail(v["routes"], inst)} for k, v in picks.items()},
            "pareto": [{"cost": s["cost"], "co2_kg": s["co2_kg"]} for s in front],
            "baselines": baselines, "history": history,
            "fleet_plan": fleet_plan(district, inst["capacity"], inst["kg_per_line"])}


def benchmark(district, n_customers=60, stops_per_route=12, pop_size=80, generations=120,
              mutpb=0.2, runs=5) -> dict:
    """Repeats the optimiser with different seeds to show how stable the result is."""
    inst = build_instance(district, n_customers, stops_per_route)
    args = (inst["demand"], inst["dist"], inst["capacity"])
    co2, cost = [], []
    for seed in range(runs):
        front, _ = nsga2(*args, pop_size=pop_size, generations=generations, mutpb=mutpb, seed=seed)
        co2.append(min(s["co2_kg"] for s in front))
        cost.append(min(s["cost"] for s in front))
    rows = []
    for name, fn in BASELINES.items():
        b = plan_stats(fn(*args), *args)
        rows.append({"baseline": name, "baseline_co2_kg": b["co2_kg"], "baseline_cost": b["cost"],
                     "co2_saving_%": float((b["co2_kg"] - np.mean(co2)) / b["co2_kg"] * 100),
                     "cost_saving_%": float((b["cost"] - np.mean(cost)) / b["cost"] * 100),
                     "runs_better_on_co2": int(sum(v < b["co2_kg"] - 1e-9 for v in co2))})
    return {"runs": runs, "source": inst["source"], "co2_mean": float(np.mean(co2)),
            "co2_std": float(np.std(co2)), "cost_mean": float(np.mean(cost)),
            "cost_std": float(np.std(cost)), "comparison": rows}
