"""Constants. Fuel and cost values are literature assumptions: Olist has no fuel data."""
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "olist"
BASE_FUEL_RATE = 0.3     # litres per km, empty vehicle
LOAD_FACTOR = 0.15       # extra litres per km at full load
EMISSION_FACTOR = 2.68   # kg CO2 per litre of diesel
COST_PER_KM = 1.2
HOLDOUT_FRACTION = 0.10
