"""
Generate data/processed/coverage.csv and print a 51-jurisdiction coverage table.
"""

from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
LOCATIONS_CSV = PROCESSED_DIR / "locations.csv"
SOLD_CSV = PROCESSED_DIR / "sold_listings.csv"
COVERAGE_OUT = PROCESSED_DIR / "coverage.csv"


def main():
    if not LOCATIONS_CSV.exists():
        raise FileNotFoundError(f"Missing {LOCATIONS_CSV}. Run `npm run data:prepare` first.")

    loc_df = pd.read_csv(LOCATIONS_CSV, dtype={"zip": str})
    sales_df = pd.read_csv(SOLD_CSV, dtype={"zip": str}) if SOLD_CSV.exists() else pd.DataFrame(
        columns=["state", "city", "zip", "price", "living_area_sqft", "price_type"]
    )
    if not sales_df.empty:
        sales_df["ppsf"] = sales_df["price"] / sales_df["living_area_sqft"].clip(lower=1)

    rows = []
    for st in sorted(loc_df["state_code"].unique()):
        st_loc = loc_df[loc_df["state_code"] == st]
        st_sales = sales_df[sales_df["state"] == st] if not sales_df.empty else sales_df
        n_cities_loc = int(st_loc["city"].nunique())
        n_cities_sales = int(st_sales["city"].nunique()) if not st_sales.empty else 0
        n_zips_sales = int(st_sales["zip"].nunique()) if not st_sales.empty else 0
        sold_cnt = int((st_sales["price_type"] == "sold").sum()) if "price_type" in st_sales.columns and not st_sales.empty else int(len(st_sales))
        list_cnt = int((st_sales["price_type"] == "listing").sum()) if "price_type" in st_sales.columns and not st_sales.empty else 0
        total_rows = sold_cnt + list_cnt
        med_price = round(float(st_sales["price"].median()), 0) if not st_sales.empty else 0.0
        med_ppsf = round(float(st_sales["ppsf"].median()), 2) if not st_sales.empty else 0.0

        if total_rows == 0:
            print(f"WARNING: {st} has 0 sales rows.")
        elif total_rows < 200:
            print(f"WARNING: {st} has only {total_rows} rows (<200).")

        rows.append({
            "state": st,
            "cities_in_locations": n_cities_loc,
            "cities_with_sales": n_cities_sales,
            "zips_with_sales": n_zips_sales,
            "sold_rows": sold_cnt,
            "listing_rows": list_cnt,
            "total_rows": total_rows,
            "median_price": med_price,
            "median_ppsf": med_ppsf,
        })

    cov_df = pd.DataFrame(rows)
    cov_df.to_csv(COVERAGE_OUT, index=False)
    print(f"\nSaved {COVERAGE_OUT} ({len(cov_df)} jurisdictions):")
    print(cov_df.to_string(index=False))


if __name__ == "__main__":
    main()
