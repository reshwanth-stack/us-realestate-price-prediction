"""
Nationwide US Real Estate Data Preparation Pipeline.
Reads data/raw/realtor-data.zip.csv in chunks without modifying the raw file.
Produces:
  - data/processed/property_estimation.csv
  - data/processed/city_market_analysis.csv
  - data/processed/sold_listings.csv (backward-compatible)
  - data/processed/locations.csv
  - data/processed/cleaning_report.json
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_CSV = ROOT / "data" / "raw" / "realtor-data.zip.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
PROP_OUT = PROCESSED_DIR / "property_estimation.csv"
CITY_OUT = PROCESSED_DIR / "city_market_analysis.csv"
SOLD_OUT = PROCESSED_DIR / "sold_listings.csv"
LOCATIONS_OUT = PROCESSED_DIR / "locations.csv"
REPORT_OUT = PROCESSED_DIR / "cleaning_report.json"

US_50_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA",
    "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO",
    "montana": "MT", "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
    "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH",
    "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC",
    "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT",
    "virginia": "VA", "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}
CODE_TO_NAME = {v: k.title() for k, v in US_50_STATES.items()}


def normalize_state(val: object) -> str | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    if s.upper() in CODE_TO_NAME:
        return s.upper()
    return US_50_STATES.get(s.lower())


def main():
    if not RAW_CSV.exists():
        raise FileNotFoundError(f"Raw dataset not found: {RAW_CSV}")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "raw_file": str(RAW_CSV),
        "raw_rows": 0,
        "excluded_non_us_or_territories": {},
        "dropped_missing_state_or_city": 0,
        "dropped_non_positive_or_missing_price": 0,
        "extreme_prices_over_20m_investigated": 0,
        "status_counts_raw": {},
        "final_property_estimation_rows": 0,
        "city_market_analysis_rows": 0,
    }

    chunks = []
    usecols = ["status", "price", "bed", "bath", "acre_lot", "city", "state", "zip_code", "house_size", "prev_sold_date"]
    for chunk in pd.read_csv(RAW_CSV, usecols=usecols, chunksize=250_000, low_memory=False):
        report["raw_rows"] += len(chunk)
        for st, cnt in chunk["status"].fillna("unknown").value_counts().items():
            report["status_counts_raw"][st] = report["status_counts_raw"].get(st, 0) + int(cnt)

        chunk["state_code"] = chunk["state"].apply(normalize_state)
        non_us = chunk[chunk["state_code"].isna()]["state"].fillna("MISSING").value_counts()
        for k, v in non_us.items():
            report["excluded_non_us_or_territories"][str(k)] = report["excluded_non_us_or_territories"].get(str(k), 0) + int(v)

        chunk = chunk.dropna(subset=["state_code", "city"]).copy()
        chunk["price"] = pd.to_numeric(chunk["price"], errors="coerce")
        bad_price = chunk["price"].isna() | (chunk["price"] <= 0)
        report["dropped_non_positive_or_missing_price"] += int(bad_price.sum())
        chunk = chunk[~bad_price].copy()

        report["extreme_prices_over_20m_investigated"] += int((chunk["price"] > 20_000_000).sum())
        # Cap/filter extreme impossible prices (> $50M) while preserving genuine luxury up to $50M
        chunk = chunk[(chunk["price"] >= 10_000) & (chunk["price"] <= 50_000_000)].copy()

        chunk["city"] = chunk["city"].astype(str).str.strip().str.title()
        chunk["zip"] = chunk["zip_code"].astype(str).str.replace(r"\.0$", "", regex=True).str.strip().str.zfill(5)
        chunk = chunk[chunk["zip"].str.match(r"^\d{5}$")].copy()

        chunk["bedrooms"] = pd.to_numeric(chunk["bed"], errors="coerce").clip(lower=1, upper=10)
        chunk["bathrooms"] = pd.to_numeric(chunk["bath"], errors="coerce").clip(lower=0.5, upper=10)
        chunk["living_area_sqft"] = pd.to_numeric(chunk["house_size"], errors="coerce").clip(lower=300, upper=15_000)
        chunk["lot_area_sqft"] = (pd.to_numeric(chunk["acre_lot"], errors="coerce").clip(lower=0, upper=100) * 43560.0).round(0)
        chunk["sold_date"] = chunk["prev_sold_date"].fillna("")
        chunk["status"] = chunk["status"].fillna("unknown").astype(str).str.lower()
        chunk["state"] = chunk["state_code"]

        chunks.append(
            chunk[["state", "city", "zip", "price", "bedrooms", "bathrooms", "living_area_sqft", "lot_area_sqft", "sold_date", "status"]]
        )

    df = pd.concat(chunks, ignore_index=True)
    df = df.drop_duplicates(subset=["state", "city", "zip", "price", "bedrooms", "bathrooms", "living_area_sqft", "status"])

    # 1. Individual property estimation dataset (advertised listing price target: for_sale)
    prop_df = df[df["status"] == "for_sale"].copy()
    prop_df.to_csv(PROP_OUT, index=False)
    report["final_property_estimation_rows"] = int(len(prop_df))

    # 2. Backward-compatible sold_listings.csv (tag price_type = sold | listing)
    df["price_type"] = np.where(df["status"] == "sold", "sold", "listing")
    df.head(250_000).to_csv(SOLD_OUT, index=False)

    # 3. City-level market analysis dataset (listing-market statistics)
    valid_ppsf = prop_df[(prop_df["living_area_sqft"] >= 300) & (prop_df["price"] > 0)].copy()
    valid_ppsf["ppsf"] = valid_ppsf["price"] / valid_ppsf["living_area_sqft"]
    ppsf_city = valid_ppsf.groupby(["state", "city"])["ppsf"].median().rename("median_ppsf")

    city_df = (
        df.groupby(["state", "city"])
        .agg(
            listings=("price", "count"),
            median_listing_price=("price", "median"),
            mean_listing_price=("price", "mean"),
            min_price=("price", "min"),
            max_price=("price", "max"),
            median_bedrooms=("bedrooms", "median"),
            median_bathrooms=("bathrooms", "median"),
            median_house_size=("living_area_sqft", "median"),
            for_sale_count=("status", lambda s: int((s == "for_sale").sum())),
            sold_count=("status", lambda s: int((s == "sold").sum())),
            ready_to_build_count=("status", lambda s: int((s == "ready_to_build").sum())),
        )
        .reset_index()
        .merge(ppsf_city, on=["state", "city"], how="left")
    )
    city_df["data_label"] = "Listing-market statistics (not verified sale-market statistics)"
    city_df.to_csv(CITY_OUT, index=False)
    report["city_market_analysis_rows"] = int(len(city_df))

    # 4. Locations lookup
    loc_df = df[["state", "city", "zip"]].drop_duplicates().copy()
    loc_df["state_name"] = loc_df["state"].map(CODE_TO_NAME)
    loc_df.to_csv(LOCATIONS_OUT, index=False)

    REPORT_OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Prepared {len(df):,} cleaned rows from {report['raw_rows']:,} raw rows.")
    print(f"Property estimation rows (for_sale): {len(prop_df):,} | City summaries: {len(city_df):,}")


if __name__ == "__main__":
    main()
