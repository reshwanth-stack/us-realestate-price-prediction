"""
Prepare NestWorth datasets:
1. Download GeoNames US.zip into data/raw/geo/ and build data/processed/locations.csv
   (all 50 states + DC, every city & ZIP, zero-padded 5-digit ZIPs).
2. Clean Kaggle sales data (data/raw/kaggle/*.csv) into data/processed/sold_listings.csv & .parquet,
   printing before/after row counts for every filter.
"""

import io
import sys
import urllib.request
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_GEO_DIR = ROOT / "data" / "raw" / "geo"
RAW_KAGGLE_DIR = ROOT / "data" / "raw" / "kaggle"
PROCESSED_DIR = ROOT / "data" / "processed"
LOCATIONS_OUT = PROCESSED_DIR / "locations.csv"
SOLD_CSV_OUT = PROCESSED_DIR / "sold_listings.csv"
SOLD_PARQUET_OUT = PROCESSED_DIR / "sold_listings.parquet"
GEONAMES_URL = "https://download.geonames.org/export/zip/US.zip"

STATE_NAME_TO_CODE = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "district of columbia": "DC",
    "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL",
    "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR",
    "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
    "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA",
    "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}
CODE_TO_STATE_NAME = {v: k.title() for k, v in STATE_NAME_TO_CODE.items()}
CODE_TO_STATE_NAME["DC"] = "District of Columbia"


def build_geonames_locations() -> pd.DataFrame:
    RAW_GEO_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_GEO_DIR / "US.zip"
    if not zip_path.exists():
        print(f"Downloading {GEONAMES_URL}...")
        req = urllib.request.Request(GEONAMES_URL, headers={"User-Agent": "NestWorth/1.0"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            zip_path.write_bytes(resp.read())

    rows = []
    with zipfile.ZipFile(zip_path) as zf:
        with zf.open("US.txt") as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 11:
                    continue
                z = parts[1].strip().zfill(5)
                city = " ".join(parts[2].strip().split()).title()
                state_code = parts[4].strip().upper()
                county = " ".join(parts[5].strip().split()).title() or city
                if state_code not in CODE_TO_STATE_NAME or not z.isdigit():
                    continue
                try:
                    lat, lon = float(parts[9]), float(parts[10])
                except ValueError:
                    continue
                rows.append({
                    "state": CODE_TO_STATE_NAME[state_code],
                    "state_code": state_code,
                    "city": city,
                    "zip": z,
                    "county": county,
                    "lat": lat,
                    "lon": lon,
                })

    loc_df = pd.DataFrame(rows).drop_duplicates(subset=["state_code", "city", "zip"])
    loc_df.to_csv(LOCATIONS_OUT, index=False)
    print(
        f"Built {LOCATIONS_OUT}: {len(loc_df):,} ZIP rows, "
        f"{loc_df['city'].nunique():,} cities, {loc_df['state_code'].nunique()} states/DC."
    )
    return loc_df


def normalize_state(val: str) -> str | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    if s.upper() in CODE_TO_STATE_NAME:
        return s.upper()
    return STATE_NAME_TO_CODE.get(s.lower())


def clean_sales_data():
    kaggle_csvs = list(RAW_KAGGLE_DIR.glob("*.csv"))
    if not kaggle_csvs:
        print(
            "\n[ERROR] No Kaggle CSV found in data/raw/kaggle/.\n"
            "Run `npm run data:download` first (requires ~/.kaggle/kaggle.json).\n",
            file=sys.stderr,
        )
        sys.exit(1)

    src_path = kaggle_csvs[0]
    print(f"Reading Kaggle dataset: {src_path.name}")
    df = pd.read_csv(src_path, low_memory=False)
    print(f"  Raw rows: {len(df):,}")

    # Map canonical columns
    col_map = {
        "zip_code": "zip",
        "bed": "bedrooms",
        "bath": "bathrooms",
        "house_size": "living_area_sqft",
        "prev_sold_date": "sold_date",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    if "acre_lot" in df.columns and "lot_area_sqft" not in df.columns:
        df["lot_area_sqft"] = pd.to_numeric(df["acre_lot"], errors="coerce") * 43560.0

    # Drop personal/address fields if present
    for drop_col in ["street", "address", "brokered_by", "owner", "owner_name"]:
        if drop_col in df.columns:
            df = df.drop(columns=[drop_col])

    # Drop missing required fields
    req = ["price", "bedrooms", "bathrooms", "living_area_sqft", "zip", "state", "city"]
    df = df.dropna(subset=[c for c in req if c in df.columns]).copy()
    print(f"  After dropping missing required fields: {len(df):,}")

    df["state_code"] = df["state"].apply(normalize_state)
    df = df.dropna(subset=["state_code"]).copy()
    df["state"] = df["state_code"]
    df["city"] = df["city"].astype(str).str.strip().str.title()
    df["zip"] = df["zip"].astype(str).str.replace(r"\.0$", "", regex=True).str.strip().str.zfill(5)
    df = df[df["zip"].str.match(r"^\d{5}$")].copy()

    for col in ["price", "bedrooms", "bathrooms", "living_area_sqft", "lot_area_sqft"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["lot_area_sqft"] = df["lot_area_sqft"].fillna(6500.0).clip(lower=0, upper=100 * 43560.0)

    # Sensible bounds
    df = df[
        (df["price"].between(10_000, 20_000_000))
        & (df["living_area_sqft"].between(300, 15_000))
        & (df["bedrooms"].between(1, 10))
        & (df["bathrooms"].between(0.5, 10))
    ].copy()
    print(f"  After bounds filtering: {len(df):,}")

    # Deduplicate
    df = df.drop_duplicates(subset=["state", "city", "zip", "price", "bedrooms", "bathrooms", "living_area_sqft"])
    print(f"  After deduplication: {len(df):,}")

    # Per-state IQR / percentile PPSF outlier removal (1st to 99th percentile)
    df["ppsf"] = df["price"] / df["living_area_sqft"]
    q_low = df.groupby("state")["ppsf"].transform(lambda s: s.quantile(0.01))
    q_high = df.groupby("state")["ppsf"].transform(lambda s: s.quantile(0.99))
    df = df[(df["ppsf"] >= q_low) & (df["ppsf"] <= q_high)].drop(columns=["ppsf"]).copy()
    print(f"  After per-state PPSF outlier removal: {len(df):,}")

    # Sold primary + for_sale fallback for states with < 200 sold rows
    status_col = df["status"].astype(str).str.lower() if "status" in df.columns else pd.Series("sold", index=df.index)
    sold_df = df[status_col == "sold"].copy()
    sold_df["price_type"] = "sold"

    listing_df = df[status_col == "for_sale"].copy()
    listing_df["price_type"] = "listing"

    sold_counts = sold_df.groupby("state").size().to_dict()
    thin_states = [st for st in df["state"].unique() if sold_counts.get(st, 0) < 200]
    fallback_listings = listing_df[listing_df["state"].isin(thin_states)].copy()

    final_df = pd.concat([sold_df, fallback_listings], ignore_index=True)
    keep_cols = [
        "state", "city", "zip", "price", "bedrooms", "bathrooms",
        "living_area_sqft", "lot_area_sqft", "sold_date", "price_type",
    ]
    for c in keep_cols:
        if c not in final_df.columns:
            final_df[c] = ""
    final_df = final_df[keep_cols]

    final_df.to_csv(SOLD_CSV_OUT, index=False)
    try:
        final_df.to_parquet(SOLD_PARQUET_OUT, index=False)
    except Exception:
        pass
    print(f"  Saved {SOLD_CSV_OUT}: {len(final_df):,} rows (sold={len(sold_df):,}, listing_fallback={len(fallback_listings):,})")


if __name__ == "__main__":
    build_geonames_locations()
    clean_sales_data()
