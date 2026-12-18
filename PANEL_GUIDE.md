# Panel guide

## Read this first: what changed from the notebook, and why
| Notebook | Problem | This app |
|---|---|---|
| Naive and forecast routes were evaluated with *different* demand (all demand × one ratio) | Lower weights give lower CO₂ even with identical routes | Every method is scored on the same orders |
| NSGA-II settings chosen by the highest emission improvement | Picks the most favourable result | Fixed, visible settings plus a multi-seed test |
| Forecast model picked by test-set error | Test data leaks into selection | Picked on a separate validation window |
| Forecast ratio used the test week's actual count | Uses information from the target week | Forecast is used for fleet planning |

**If your report or slides quote the notebook's improvement percentages, replace them** with
results from this app on the real data, and tell your guide about the change.

## 5-minute demo
1. Problem: deliveries cost money and emit CO₂; demand changes weekly.
2. Forecast tab: model table, validation versus test.
3. Live routes: show "Baseline: Arrival order", then "Cheapest". The difference is easy to see.
4. Comparison tab: table, then the stability test.
5. Finish with limitations and future work.

Run it once before the review, keep the tab open, and record a short screen video as a backup.
The API does the forecasting on first use, so warm up each district you plan to show.

## Likely questions
**Why NSGA-II?** Vehicle routing is NP-hard and we have two objectives. NSGA-II returns a set of trade-offs.

**Why is the Pareto front so small?** Cost depends on distance, and CO₂ on distance and load, so the two are
strongly correlated. A shorter route is usually also greener. Say this openly.

**What makes it hybrid?** The starting population includes Clarke-Wright and nearest-neighbour solutions,
and final routes are improved by 2-opt.

**Is it much better than Clarke-Wright?** Usually only by a few percent. It is much better than
nearest neighbour or unoptimised order. Because it starts from the heuristics, it cannot be worse than them.

**Where does forecasting affect the result?** It estimates how many vehicle loads to book. Daily routes use
the orders actually received.

**How is CO₂ calculated?** km × (0.3 + 0.15 × load fraction) litres × 2.68 kg CO₂ per litre.
The fuel rates are assumptions, not measurements.

**What is a "district"?** A Brazilian state in this dataset.

## Limitations (state them yourself)
Straight-line distances, a single depot, state-wide sampled customers, no time windows or traffic,
assumed fuel constants, unlimited identical vehicles.

## Future work
Road distances (OSRM), multiple depots, time windows, electric vehicles.
