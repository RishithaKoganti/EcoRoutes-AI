"""Loads the Olist CSVs, or builds clearly-labelled synthetic demo data if they are absent."""
from functools import lru_cache

import numpy as np
import pandas as pd

from .config import DATA_DIR

FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "products": "olist_products_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geo": "olist_geolocation_dataset.csv",
}
COLUMNS = ["order_id", "customer_id", "state", "timestamp", "weight_kg",
           "cust_lat", "cust_lng", "seller_lat", "seller_lng"]


def has_real_data() -> bool:
    return all((DATA_DIR / f).exists() for f in FILES.values())


def _load_olist() -> pd.DataFrame:
    t = {k: pd.read_csv(DATA_DIR / f) for k, f in FILES.items()}
    geo = t["geo"]
    # Drop GPS points outside Brazil (the raw file contains a few).
    geo = geo[geo.geolocation_lat.between(-34, 6) & geo.geolocation_lng.between(-74, -34)]
    geo = geo.groupby("geolocation_zip_code_prefix")[["geolocation_lat", "geolocation_lng"]].mean()

    df = (t["items"]
          .merge(t["products"][["product_id", "product_weight_g"]], on="product_id")
          .merge(t["orders"][["order_id", "customer_id", "order_purchase_timestamp", "order_status"]], on="order_id")
          .merge(t["customers"][["customer_id", "customer_zip_code_prefix", "customer_state"]], on="customer_id")
          .merge(t["sellers"][["seller_id", "seller_zip_code_prefix"]], on="seller_id"))
    for who, col in (("cust", "customer_zip_code_prefix"), ("seller", "seller_zip_code_prefix")):
        g = geo.rename(columns={"geolocation_lat": f"{who}_lat", "geolocation_lng": f"{who}_lng"})
        df = df.merge(g, left_on=col, right_index=True)

    df = df[df.order_status == "delivered"].dropna(subset=["product_weight_g"])
    df = df.assign(state=df.customer_state,
                   timestamp=pd.to_datetime(df.order_purchase_timestamp),
                   weight_kg=df.product_weight_g / 1000)
    return df[COLUMNS].reset_index(drop=True)


def make_demo_data(seed: int = 42) -> pd.DataFrame:
    """SYNTHETIC orders for running the app without the dataset. Never quote these results."""
    rng = np.random.default_rng(seed)
    cities = {"SP": (-23.55, -46.63, 220), "RJ": (-22.91, -43.30, 100), "MG": (-19.92, -43.94, 85)}
    frames = []
    weeks = pd.date_range("2017-01-02", periods=86, freq="W-MON")
    for state, (lat, lng, base) in cities.items():
        for i, week in enumerate(weeks):
            level = base * (0.4 + 0.6 * i / len(weeks)) * (1 + 0.15 * np.sin(2 * np.pi * i / 4))
            n = max(int(rng.normal(level, level * 0.08)), 15)
            frames.append(pd.DataFrame({
                "order_id": [f"{state}-{i}-{k}" for k in range(n)],
                "customer_id": [f"C-{state}-{i}-{k}" for k in range(n)],
                "state": state,
                "timestamp": week + pd.to_timedelta(rng.integers(0, 7 * 24 * 60, n), unit="m"),
                "weight_kg": rng.lognormal(0.0, 0.9, n),
                "cust_lat": rng.normal(lat, 0.07, n),
                "cust_lng": rng.normal(lng, 0.09, n),
                "seller_lat": lat + rng.normal(0, 0.01, n),
                "seller_lng": lng + rng.normal(0, 0.01, n),
            }))
    return pd.concat(frames, ignore_index=True)[COLUMNS]


@lru_cache(maxsize=1)
def load_data():
    """Returns (dataframe, source) where source is 'olist' or 'demo'."""
    if has_real_data():
        return _load_olist(), "olist"
    return make_demo_data(), "demo"
