"""Capacitated VRP with two objectives (cost, CO2), solved by a hybrid NSGA-II.

Hybrid = population seeded with Clarke-Wright and nearest-neighbour tours,
then 2-opt polishing of the final Pareto solutions.
"""
import random
import threading

import numpy as np
from deap import algorithms, base, creator, tools

from .config import BASE_FUEL_RATE, COST_PER_KM, EMISSION_FACTOR, LOAD_FACTOR

if not hasattr(creator, "FitnessMulti"):
    creator.create("FitnessMulti", base.Fitness, weights=(-1.0, -1.0))
    creator.create("Individual", list, fitness=creator.FitnessMulti)

_LOCK = threading.Lock()  # DEAP uses the global random state


def distance_matrix(coords) -> np.ndarray:
    """Haversine (straight-line) distances in km. Index 0 is the depot."""
    lat, lng = np.radians(np.asarray(coords, float)).T
    a = (np.sin((lat[:, None] - lat) / 2) ** 2
         + np.cos(lat[:, None]) * np.cos(lat) * np.sin((lng[:, None] - lng) / 2) ** 2)
    return 2 * 6371 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def split_routes(order, demand, capacity):
    routes, current, load = [], [], 0.0
    for c in order:
        if current and load + demand[c] > capacity:
            routes.append(current)
            current, load = [], 0.0
        current.append(c)
        load += demand[c]
    if current:
        routes.append(current)
    return routes


def route_stats(route, demand, dist, capacity):
    """(km, CO2 kg) for one vehicle. Fuel rate falls as parcels are delivered."""
    load = sum(demand[c] for c in route)
    prev, km, litres = 0, 0.0, 0.0
    for c in route:
        d = dist[prev][c + 1]
        km += d
        litres += d * (BASE_FUEL_RATE + load / capacity * LOAD_FACTOR)
        load -= demand[c]
        prev = c + 1
    km += dist[prev][0]
    litres += dist[prev][0] * BASE_FUEL_RATE
    return float(km), float(litres * EMISSION_FACTOR)


def plan_stats(routes, demand, dist, capacity) -> dict:
    stats = [route_stats(r, demand, dist, capacity) for r in routes]
    km = sum(s[0] for s in stats)
    return {"distance_km": km, "cost": km * COST_PER_KM,
            "co2_kg": sum(s[1] for s in stats), "vehicles": len(routes)}


def arrival_order_routes(demand, dist, capacity):
    """Baseline 1: serve customers in the order they ordered (no optimisation)."""
    return split_routes(range(len(demand)), demand, capacity)


def nearest_neighbour_routes(demand, dist, capacity):
    """Baseline 2: always drive to the closest customer that still fits."""
    left, routes = set(range(len(demand))), []
    while left:
        route, load, pos = [], 0.0, 0
        while True:
            fits = [c for c in left if not route or load + demand[c] <= capacity]
            if not fits:
                break
            c = min(fits, key=lambda i: dist[pos][i + 1])
            route.append(c)
            left.remove(c)
            load += demand[c]
            pos = c + 1
        routes.append(route)
    return routes


def savings_routes(demand, dist, capacity):
    """Baseline 3: Clarke-Wright savings heuristic (1964)."""
    n = len(demand)
    routes = {i: [i] for i in range(n)}
    owner = list(range(n))
    savings = sorted(((dist[0][i + 1] + dist[0][j + 1] - dist[i + 1][j + 1], i, j)
                      for i in range(n) for j in range(i + 1, n)), reverse=True)
    for _, i, j in savings:
        a, b = owner[i], owner[j]
        if a == b:
            continue
        ra, rb = routes[a], routes[b]
        if i not in (ra[0], ra[-1]) or j not in (rb[0], rb[-1]):
            continue
        if sum(demand[c] for c in ra + rb) > capacity:
            continue
        if ra[-1] != i:
            ra.reverse()
        if rb[0] != j:
            rb.reverse()
        for c in rb:
            owner[c] = a
        routes[a] = ra + rb
        del routes[b]
    return list(routes.values())


def two_opt(route, demand, dist, capacity, objective):
    """Reverses segments of a route while that lowers the objective (0=km, 1=CO2)."""
    best, score = list(route), route_stats(route, demand, dist, capacity)[objective]
    improved = True
    while improved:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 2, len(best) + 1):
                trial = best[:i] + best[i:j][::-1] + best[j:]
                s = route_stats(trial, demand, dist, capacity)[objective]
                if s < score - 1e-9:
                    best, score, improved = trial, s, True
    return best


def pareto(solutions):
    """Keeps non-dominated, distinct (cost, CO2) solutions, sorted by cost."""
    front, best_co2 = [], float("inf")
    for s in sorted(solutions, key=lambda s: (s["cost"], s["co2_kg"])):
        if s["co2_kg"] < best_co2 - 1e-9:
            front.append(s)
            best_co2 = s["co2_kg"]
    return front


def nsga2(demand, dist, capacity, pop_size=100, generations=150, cxpb=0.7, mutpb=0.2, seed=0):
    n = len(demand)

    def evaluate(ind):
        s = plan_stats(split_routes(ind, demand, capacity), demand, dist, capacity)
        return s["cost"], s["co2_kg"]

    with _LOCK:
        random.seed(seed)
        tb = base.Toolbox()
        tb.register("individual", lambda: creator.Individual(random.sample(range(n), n)))
        tb.register("mate", tools.cxOrdered)
        # Segment reversal suits routing; a swap-shuffle keeps diversity.
        def mutate(ind):
            if random.random() < 0.7:
                i, j = sorted(random.sample(range(n + 1), 2))
                ind[i:j] = ind[i:j][::-1]
            else:
                tools.mutShuffleIndexes(ind, indpb=2 / n)
            return (ind,)
        tb.register("mutate", mutate)
        tb.register("select", tools.selNSGA2)
        tb.register("evaluate", evaluate)

        pop = [tb.individual() for _ in range(pop_size)]
        for k, heuristic in enumerate((savings_routes, nearest_neighbour_routes)):
            pop[k] = creator.Individual([c for r in heuristic(demand, dist, capacity) for c in r])
        for ind in pop:
            ind.fitness.values = evaluate(ind)

        stats = tools.Statistics(lambda ind: ind.fitness.values)
        stats.register("min", lambda vals: tuple(float(v) for v in np.min(vals, axis=0)))
        pop, log = algorithms.eaMuPlusLambda(pop, tb, mu=pop_size, lambda_=pop_size, cxpb=cxpb,
                                             mutpb=mutpb, ngen=generations, stats=stats, verbose=False)
        front = tools.sortNondominated(pop, len(pop), first_front_only=True)[0]

    # Polish for each objective, and also offer the heuristic plans as candidates.
    unique = {tuple(ind): split_routes(ind, demand, capacity) for ind in front}
    plans = list(unique.values())[:10]
    plans += [savings_routes(demand, dist, capacity), nearest_neighbour_routes(demand, dist, capacity)]
    solutions = []
    for routes in plans:
        for objective in (0, 1):
            polished = [two_opt(r, demand, dist, capacity, objective) for r in routes]
            solutions.append({**plan_stats(polished, demand, dist, capacity), "routes": polished})

    history = [{"generation": r["gen"], "best_cost": r["min"][0], "best_co2": r["min"][1]} for r in log]
    return pareto(solutions), history
