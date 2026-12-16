import json
from contextlib import asynccontextmanager
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parent.parent.parent
CSV_PATH = ROOT / "data" / "processed" / "sold_listings.csv"
CITY_PATH = ROOT / "data" / "processed" / "city_market_analysis.csv"
COVERAGE_PATH = ROOT / "data" / "processed" / "coverage.csv"
ARTEFACT_PATH = ROOT / "ml" / "artefacts" / "model_latest.joblib"

STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}

app_state: dict = {"artefact": None, "lookup": None, "df": None}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if CSV_PATH.exists():
        df = pd.read_csv(CSV_PATH, dtype={"zip": str})
        df["zip"] = df["zip"].astype(str).str.zfill(5)
        app_state["df"] = df
        df["ppsf"] = df["price"] / df["living_area_sqft"].clip(lower=1)
        zip_stats = (
            df.groupby(["state", "city", "zip"])
            .agg(count=("price", "count"), median_price=("price", "median"), median_ppsf=("ppsf", "median"), median_lot=("lot_area_sqft", "median"))
            .reset_index()
            .sort_values(["state", "city", "count"], ascending=[True, True, False])
        )
    else:
        zip_stats = pd.DataFrame(columns=["state", "city", "zip", "count", "median_price", "median_ppsf", "median_lot"])

    if CITY_PATH.exists():
        cdf = pd.read_csv(CITY_PATH)
        city_stats = cdf.rename(columns={"listings": "count", "median_listing_price": "median_price"})[
            ["state", "city", "count", "median_price", "median_ppsf"]
        ].fillna(0)
        state_stats = (
            city_stats.groupby("state")
            .agg(count=("count", "sum"), median_price=("median_price", "median"), median_ppsf=("median_ppsf", "median"))
            .reset_index()
        )
        loc_path = ROOT / "data" / "processed" / "locations.csv"
        if loc_path.exists():
            ldf = pd.read_csv(loc_path, dtype={"zip": str})
            ldf["zip"] = ldf["zip"].astype(str).str.zfill(5)
            merged_zips = ldf[["state", "city", "zip"]].merge(
                zip_stats, on=["state", "city", "zip"], how="left"
            ).fillna({"count": 0, "median_price": 0, "median_ppsf": 0, "median_lot": 6500})
            zips_records = merged_zips.sort_values(["state", "city", "count"], ascending=[True, True, False]).to_dict(orient="records")
        else:
            zips_records = zip_stats.to_dict(orient="records")
        app_state["lookup"] = {
            "is_demo_data": False,
            "total_records": int(city_stats["count"].sum()),
            "date_range": "Real Kaggle Dataset",
            "active_markets": int(len(city_stats)),
            "national_median_price": round(float(city_stats["median_price"].median()), 0),
            "national_median_ppsf": round(float(city_stats["median_ppsf"].median()), 2),
            "zips": zips_records,
            "cities": city_stats.to_dict(orient="records"),
            "states": state_stats.to_dict(orient="records"),
        }
    if ARTEFACT_PATH.exists():
        app_state["artefact"] = joblib.load(ARTEFACT_PATH)
    yield


app = FastAPI(title="NestWorth API", version="1.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_origin_regex=r"http://.*:3000",
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class EstimateRequest(BaseModel):
    state: str = Field(..., min_length=2, max_length=2)
    city: str = Field(..., min_length=1, max_length=100)
    zip: str = Field(..., pattern=r"^\d{5}$")
    bedrooms: int = Field(..., ge=1, le=10)
    bathrooms: float = Field(..., ge=1.0, le=8.0)
    living_area_sqft: float = Field(..., ge=250, le=20000)
    lot_area_sqft: float = Field(..., ge=250, le=2000000)

    @model_validator(mode="after")
    def check_realistic(self):
        if self.bedrooms >= 5 and self.living_area_sqft < 700:
            raise ValueError(f"Unrealistic input: {self.bedrooms} bedrooms in {int(self.living_area_sqft)} sq ft.")
        if self.living_area_sqft / self.bedrooms < 110:
            raise ValueError("Living area is too small for the selected number of bedrooms.")
        return self


@app.get("/api/v1/health")
def health():
    lkp = app_state.get("lookup") or {}
    art = app_state.get("artefact") or {}
    return {
        "status": "ok",
        "model_loaded": bool(art),
        "model_version": art.get("model_version"),
        "states_count": len(lkp.get("states", [])),
        "is_demo_data": lkp.get("is_demo_data", True),
    }


@app.get("/api/v1/states")
def get_states():
    lkp = app_state.get("lookup") or {}
    return [
        {"code": s["state"], "name": STATE_NAMES.get(s["state"], s["state"]), "count": s["count"]}
        for s in sorted(lkp.get("states", []), key=lambda x: x["state"])
    ]


@app.get("/api/v1/cities")
def get_cities(state: str = Query(..., min_length=2, max_length=2)):
    lkp = app_state.get("lookup") or {}
    st = state.upper()
    cities = [c for c in lkp.get("cities", []) if c["state"] == st]
    return sorted(cities, key=lambda x: x["city"])


@app.get("/api/v1/zips")
def get_zips(state: str = Query(...), city: str = Query(...)):
    lkp = app_state.get("lookup") or {}
    st = state.upper()
    zips = [
        z for z in lkp.get("zips", [])
        if z["state"] == st and z["city"].lower() == city.lower()
    ]
    return sorted(zips, key=lambda x: x["count"], reverse=True)


@app.get("/api/v1/market-overview")
def market_overview(state: str = Query(default="ALL")):
    lkp = app_state.get("lookup")
    if not lkp:
        raise HTTPException(status_code=503, detail="Location lookup not loaded.")
    states_all = lkp["states"]
    sorted_states = sorted(states_all, key=lambda x: x["median_price"], reverse=True)
    if state == "ALL" or not state:
        kpis = {
            "homes_sold": lkp["total_records"],
            "typical_price": lkp["national_median_price"],
            "states_covered": len(states_all),
            "price_per_sqft": lkp["national_median_ppsf"],
        }
    else:
        st = state.upper()
        st_row = next((s for s in states_all if s["state"] == st), None)
        if not st_row:
            raise HTTPException(status_code=404, detail=f"State {st} not found.")
        kpis = {
            "homes_sold": st_row["count"],
            "typical_price": round(st_row["median_price"], 0),
            "states_covered": 1,
            "price_per_sqft": round(st_row["median_ppsf"], 2),
        }
    return {
        "scope": state,
        "date_range": lkp.get("date_range", "2023–2026"),
        "is_demo_data": lkp["is_demo_data"],
        "kpis": kpis,
        "states": states_all,
        "most_expensive": sorted_states[:10],
        "most_affordable": list(reversed(sorted_states[-10:])),
    }


@app.get("/api/v1/coverage")
def get_coverage():
    if not COVERAGE_PATH.exists():
        return []
    return json.loads(COVERAGE_PATH.read_text(encoding="utf-8"))


@app.post("/api/v1/similar-homes")
def similar_homes(payload: EstimateRequest):
    return get_comps(payload)


@app.get("/api/v1/market-pulse")
def market_pulse(state: str = Query(default="ALL")):
    lkp = app_state.get("lookup")
    if not lkp:
        raise HTTPException(status_code=503, detail="Location lookup not loaded.")

    states_all = lkp["states"]
    sorted_states = sorted(states_all, key=lambda x: x["median_price"], reverse=True)

    if state == "ALL" or not state:
        kpis = {
            "sold_inventory": lkp["total_records"],
            "median_price": lkp["national_median_price"],
            "active_markets": lkp["active_markets"],
            "median_ppsf": lkp["national_median_ppsf"],
        }
    else:
        st = state.upper()
        st_row = next((s for s in states_all if s["state"] == st), None)
        if not st_row:
            raise HTTPException(status_code=404, detail=f"State {st} not found.")
        st_zips = [z for z in lkp["zips"] if z["state"] == st]
        kpis = {
            "sold_inventory": st_row["count"],
            "median_price": round(st_row["median_price"], 0),
            "active_markets": len(st_zips),
            "median_ppsf": round(st_row["median_ppsf"], 2),
        }

    return {
        "scope": state,
        "is_demo_data": lkp["is_demo_data"],
        "kpis": kpis,
        "states": states_all,
        "top_states": sorted_states[:10],
        "bottom_states": list(reversed(sorted_states[-10:])),
    }


@app.post("/api/v1/estimate")
def estimate(payload: EstimateRequest):
    art = app_state.get("artefact")
    lkp = app_state.get("lookup")
    if not art or not lkp:
        raise HTTPException(status_code=503, detail="Model or lookup not loaded.")

    st = payload.state.upper()
    zip_row = next((z for z in lkp["zips"] if z["zip"] == payload.zip), None)
    city_row = next((c for c in lkp["cities"] if c["state"] == st and c["city"].lower() == payload.city.lower()), None)
    state_row = next((s for s in lkp["states"] if s["state"] == st), None)

    if zip_row and zip_row["count"] >= 10:
        local_ppsf = zip_row["median_ppsf"]
        local_lot = zip_row["median_lot"]
        zip_median_price = zip_row["median_price"]
        confidence = "High"
        confidence_reason = f"Based on {zip_row['count']} sold records in ZIP {payload.zip}"
        spread_mult = 1.0
    elif city_row:
        local_ppsf = city_row["median_ppsf"]
        local_lot = 7000.0
        zip_median_price = city_row["median_price"]
        confidence = "Medium"
        confidence_reason = "Limited ZIP records; using city-level benchmark"
        spread_mult = 1.25
    elif state_row:
        local_ppsf = state_row["median_ppsf"]
        local_lot = 7000.0
        zip_median_price = state_row["median_price"]
        confidence = "Low"
        confidence_reason = "Using state-level fallback; wider uncertainty range"
        spread_mult = 1.5
    else:
        local_ppsf = lkp["national_median_ppsf"]
        local_lot = 7000.0
        zip_median_price = lkp["national_median_price"]
        confidence = "Low"
        confidence_reason = "Using national fallback; wider uncertainty range"
        spread_mult = 1.65

    state_idx = art["state_map"].get(st, 0)
    X = pd.DataFrame([{
        "living_area_sqft": float(payload.living_area_sqft),
        "log_lot_area": float(np.log1p(payload.lot_area_sqft)),
        "bedrooms": float(payload.bedrooms),
        "bathrooms": float(payload.bathrooms),
        "local_median_ppsf": float(local_ppsf),
        "local_median_lot": float(local_lot),
        "living_x_price_level": float(payload.living_area_sqft * local_ppsf),
        "state_idx": int(state_idx),
    }])

    if art["use_lgb"] and art["model"] is not None:
        X_model = X[art["feature_cols"]] if "feature_cols" in art else X
        pred = float(np.exp(art["model"].predict(X_model)[0]))
    else:
        pred = float(local_ppsf * payload.living_area_sqft)

    pred = round(pred / 500.0) * 500.0
    q90 = float(art["q90"]) * spread_mult
    lower = round((pred * (1.0 - q90)) / 500.0) * 500.0
    upper = round((pred * (1.0 + q90)) / 500.0) * 500.0
    ppsf = round(pred / payload.living_area_sqft, 2)
    pct_diff = round(((pred - zip_median_price) / zip_median_price) * 100.0, 1)

    return {
        "estimated_price": pred,
        "lower": lower,
        "upper": upper,
        "confidence": confidence,
        "confidence_reason": confidence_reason,
        "price_per_sqft": ppsf,
        "local_median_ppsf": round(local_ppsf, 2),
        "zip_median_price": round(zip_median_price, 0),
        "pct_diff_vs_zip_median": pct_diff,
        "benchmarks": [
            {"label": "Your Estimate", "value": pred},
            {"label": f"ZIP {payload.zip}", "value": round(zip_median_price, 0)},
            {"label": payload.city, "value": round(city_row["median_price"], 0) if city_row else round(zip_median_price, 0)},
            {"label": st, "value": round(state_row["median_price"], 0) if state_row else lkp["national_median_price"]},
        ],
        "model_version": art["model_version"],
        "is_demo_data": lkp["is_demo_data"],
        "disclaimer": "Estimate generated by a machine learning model on historical sales data. Not a certified appraisal or guaranteed market price.",
    }


@app.post("/api/v1/comps")
def get_comps(payload: EstimateRequest):
    df = app_state.get("df")
    if df is None:
        raise HTTPException(status_code=503, detail="Sold listings dataset not loaded.")

    sub = df[df["zip"] == payload.zip].copy()
    if len(sub) < 5:
        sub = df[(df["state"] == payload.state.upper()) & (df["city"].str.lower() == payload.city.lower())].copy()
    if len(sub) < 5:
        sub = df[df["state"] == payload.state.upper()].copy()
    if len(sub) < 5:
        sub = df.copy()

    sub["sim_dist"] = (
        (sub["living_area_sqft"] - payload.living_area_sqft).abs() / 500.0
        + (sub["bedrooms"] - payload.bedrooms).abs() * 0.8
        + (sub["bathrooms"] - payload.bathrooms).abs() * 0.6
    )
    comps = sub.sort_values("sim_dist").head(8)
    records = []
    for _, r in comps.iterrows():
        sim_score = max(60, min(99, int(round(100 - r["sim_dist"] * 8))))
        records.append({
            "sold_date": str(r["sold_date"]) if pd.notna(r["sold_date"]) else "",
            "price": float(r["price"]),
            "bedrooms": int(r["bedrooms"]) if pd.notna(r["bedrooms"]) else 3,
            "bathrooms": float(r["bathrooms"]) if pd.notna(r["bathrooms"]) else 2.0,
            "living_area_sqft": float(r["living_area_sqft"]) if pd.notna(r["living_area_sqft"]) else 1800.0,
            "lot_area_sqft": float(r["lot_area_sqft"]) if pd.notna(r["lot_area_sqft"]) else 6500.0,
            "zip": str(r["zip"]),
            "similarity_pct": sim_score,
        })
    return {"count": len(records), "comps": records}
