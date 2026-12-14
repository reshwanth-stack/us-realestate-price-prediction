"""
Generate data/processed/coverage.csv and print a 50-state coverage summary
from data/processed/property_estimation.csv and data/processed/city_market_analysis.csv.
"""

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
CITY_CSV = PROCESSED_DIR / "city_market_analysis.csv"
LOCATIONS_CSV = PROCESSED_DIR / "locations.csv"
REPORT_JSON = PROCESSED_DIR / "cleaning_report.json"
COVERAGE_OUT = PROCESSED_DIR / "coverage.csv"

US_50 = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
]


def main():
    if not CITY_CSV.exists() or not LOCATIONS_CSV.exists():
        raise FileNotFoundError("Run `python scripts/prepare_data.py` first.")

    city_df = pd.read_csv(CITY_CSV)
    loc_df = pd.read_csv(LOCATIONS_CSV, dtype={"zip": str})
    clean_rep = json.loads(REPORT_JSON.read_text(encoding="utf-8")) if REPORT_JSON.exists() else {}

    rows = []
    missing_states = []
    for st in US_50:
        st_city = city_df[city_df["state"] == st]
        st_loc = loc_df[loc_df["state"] == st]
        total_listings = int(st_city["listings"].sum()) if not st_city.empty else 0
        for_sale = int(st_city["for_sale_count"].sum()) if not st_city.empty else 0
        sold = int(st_city["sold_count"].sum()) if not st_city.empty else 0
        rtb = int(st_city["ready_to_build_count"].sum()) if not st_city.empty else 0
        n_cities = int(st_city["city"].nunique()) if not st_city.empty else 0
        n_zips = int(st_loc["zip"].nunique()) if not st_loc.empty else 0
        med_price = round(float(st_city["median_listing_price"].median()), 0) if not st_city.empty else 0.0
        med_ppsf = round(float(st_city["median_ppsf"].median()), 2) if not st_city.empty else 0.0

        if total_listings == 0:
            missing_states.append(st)
            print(f"WARNING: {st} has 0 listings.")
        elif total_listings < 200:
            print(f"WARNING: {st} has only {total_listings} listings (<200).")

        rows.append({
            "state": st,
            "cities": n_cities,
            "zips": n_zips,
            "total_listings": total_listings,
            "for_sale": for_sale,
            "sold": sold,
            "ready_to_build": rtb,
            "median_listing_price": med_price,
            "median_ppsf": med_ppsf,
        })

    cov_df = pd.DataFrame(rows)
    cov_df.to_csv(COVERAGE_OUT, index=False)
    print(f"\nStates represented: {50 - len(missing_states)}/50 | Missing: {missing_states}")
    print(f"Total unique cities: {city_df['city'].nunique():,} | Total unique ZIPs: {loc_df['zip'].nunique():,}")
    if clean_rep.get("excluded_non_us_or_territories"):
        print(f"Excluded non-US/territories: {clean_rep['excluded_non_us_or_territories']}")
    print(f"Saved {COVERAGE_OUT}")


if __name__ == "__main__":
    main()
