# Results on the Olist data (17 December 2026)

Data: public GitHub copy (github.com/dujiaying/olist). Confirm by re-running with your own Kaggle download.
Settings: app defaults (60 sampled customers, capacity 12 average stops, population 80, 120 generations),
week of 2018-08-20, 10 seeds. Distances are straight-line.

## Routing: saving of the hybrid NSGA-II, mean of 10 seeds
| State | vs Arrival order (CO2) | vs Nearest neighbour (CO2) | vs Clarke-Wright (CO2) | vs Clarke-Wright (cost) |
|---|---|---|---|---|
| SP | 60.9% | 36.8% | 6.9% | 0.2% |
| RJ | 42.0% | 17.8% | 3.1% | 0.0% |
| MG | 64.1% | 15.6% | 8.6% | 0.6% |

The CO2 figures use the greenest solution of each run; the cost figures use the cheapest.

## Forecasting: test-window error (order lines per week)
| State | Model chosen on validation | Its test MAE | Naive test MAE | Its test R2 |
|---|---|---|---|---|
| SP | Moving average | 185.1 | 151.0 | -0.39 |
| RJ | SARIMA | 48.1 | 49.1 | -0.19 |
| MG | Moving average | 47.3 | 44.2 | -0.33 |

**Say this honestly:** forecasting is weak. R2 is negative, and only RJ beats the naive forecast, barely.
The claim you can support is about routing, not forecasting.

## Known weakness
Customers are sampled from a whole state and served from one depot, so routes run to thousands of km.
This is a planning study, not a one-day delivery schedule.
