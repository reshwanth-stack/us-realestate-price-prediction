"""
Clearly labelled SYNTHETIC demo-data generator.
Used only when real Zillow ZHVI / county sales CSVs are not present in data/raw/zillow/.
"""

import csv
from pathlib import Path
import numpy as np
import pandas as pd

LOCATIONS_CSV = Path(__file__).resolve().parent.parent / "backend" / "data" / "us_locations.csv"

STATE_BASE_PPSF = {
    "CA": 465.0, "NY": 410.0, "MA": 395.0, "WA": 355.0, "CO": 310.0,
    "HI": 520.0, "DC": 480.0, "NJ": 305.0, "OR": 295.0, "FL": 255.0,
    "TX": 215.0, "IL": 205.0, "GA": 195.0, "NC": 200.0, "AZ": 245.0,
    "UT": 260.0, "VA": 250.0, "MD": 240.0, "TN": 210.0, "OH": 155.0,
}


def generate_synthetic_training_data(n_rows: int = 3500, seed: int = 42) -> tuple[pd.DataFrame, dict]:
    """Generate synthetic property sales + ZIP/county/state market indices."""
    rng = np.random.default_rng(seed)
    if not LOCATIONS_CSV.exists():
        raise FileNotFoundError(f"Missing {LOCATIONS_CSV}. Run: python scripts/build_us_locations.py")

    with open(LOCATIONS_CSV, encoding="utf-8") as f:
        locs = list(csv.DictReader(f))

    zip_zhvi = {}
    zip_median_lot = {}
    county_zhvi = {}
    state_zhvi = {}

    for row in locs:
        st = row["state"]
        base_ppsf = STATE_BASE_PPSF.get(st, 185.0)
        z_ppsf = float(base_ppsf * rng.uniform(0.85, 1.25))
        zip_zhvi[row["zip"]] = round(z_ppsf, 2)
        zip_median_lot[row["zip"]] = float(rng.integers(4500, 11000))
        county_key = f"{st}:{row['county']}"
        county_zhvi.setdefault(county_key, []).append(z_ppsf)
        state_zhvi.setdefault(st, []).append(z_ppsf)

    county_zhvi = {k: round(float(np.mean(v)), 2) for k, v in county_zhvi.items()}
    state_zhvi = {k: round(float(np.mean(v)), 2) for k, v in state_zhvi.items()}

    records = []
    for i in range(n_rows):
        loc = locs[i % len(locs)]
        z = loc["zip"]
        st = loc["state"]
        ppsf = zip_zhvi[z]
        med_lot = zip_median_lot[z]

        bedrooms = int(rng.integers(1, 6))
        bathrooms = float(rng.choice([1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]))
        living_area = float(np.clip(650 + bedrooms * 360 + rng.normal(0, 280), 550, 5500))
        lot_area = float(np.clip(med_lot * rng.uniform(0.6, 1.8), 1200, 85000))
        sale_year = int(rng.choice([2022, 2023, 2024, 2025, 2026], p=[0.15, 0.2, 0.25, 0.25, 0.15]))

        # Realistic hedonic price formula + noise
        base_val = living_area * ppsf
        lot_adj = 1.0 + 0.06 * np.log1p(lot_area / med_lot)
        bed_bath_adj = 1.0 + 0.025 * (bedrooms - 3) + 0.035 * (bathrooms - 2.0)
        time_adj = 1.0 + 0.03 * (sale_year - 2022)
        noise = rng.normal(1.0, 0.075)
        sale_price = max(75000.0, base_val * lot_adj * bed_bath_adj * time_adj * noise)

        records.append({
            "sale_year": sale_year,
            "state": st,
            "county": loc["county"],
            "zip": z,
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "living_area_sqft": round(living_area, 0),
            "lot_area_sqft": round(lot_area, 0),
            "zip_zhvi": ppsf,
            "local_median_lot_sqft": med_lot,
            "sale_price": round(sale_price, 0),
        })

    market_lookup = {
        "zip_zhvi": zip_zhvi,
        "zip_median_lot": zip_median_lot,
        "county_zhvi": county_zhvi,
        "state_zhvi": state_zhvi,
        "national_median_ppsf": 225.0,
        "national_median_lot": 7200.0,
        "is_demo_data": True,
        "data_vintage": "2026-11 (Synthetic Demo)",
    }
    return pd.DataFrame(records), market_lookup
