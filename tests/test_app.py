import numpy as np
from fastapi.testclient import TestClient

from backend import routing
from backend.main import app

client = TestClient(app)


def toy(n=20):
    rng = np.random.default_rng(1)
    coords = rng.normal([-23.5, -46.6], 0.05, (n + 1, 2))
    return rng.uniform(0.2, 3, n), routing.distance_matrix(coords), 8.0


def assert_valid(routes, demand, capacity):
    assert sorted(c for r in routes for c in r) == list(range(len(demand)))
    assert all(sum(demand[c] for c in r) <= capacity + 1e-9 for r in routes)


def test_heuristics_give_valid_routes():
    demand, dist, cap = toy()
    for fn in (routing.arrival_order_routes, routing.nearest_neighbour_routes, routing.savings_routes):
        assert_valid(fn(demand, dist, cap), demand, cap)


def test_nsga2_is_valid_and_no_worse_than_heuristics():
    demand, dist, cap = toy()
    front, _ = routing.nsga2(demand, dist, cap, pop_size=30, generations=20)
    for s in front:
        assert_valid(s["routes"], demand, cap)
    for fn in (routing.nearest_neighbour_routes, routing.savings_routes):
        base = routing.plan_stats(fn(demand, dist, cap), demand, dist, cap)
        assert min(s["cost"] for s in front) <= base["cost"] + 1e-9
        assert min(s["co2_kg"] for s in front) <= base["co2_kg"] + 1e-9


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    code = client.get("/districts").json()["districts"][0]["code"]
    body = {"district": code, "n_customers": 20, "pop_size": 20, "generations": 10}
    r = client.post("/optimize", json=body)
    assert r.status_code == 200 and r.json()["solutions"]["Cheapest"]["routes"]
    assert client.post("/benchmark", json={**body, "runs": 2}).status_code == 200
    assert client.post("/optimize", json={**body, "district": "ZZ"}).status_code == 422
    assert client.get("/forecast/ZZ").status_code == 404
