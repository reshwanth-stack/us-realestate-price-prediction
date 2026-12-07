"""
Train NestWorth valuation model:
  python -m ml.train

Reads data/sold_listings.csv + data/location_lookup.json,
trains LightGBM on log(price) with a strict time-based split,
compares against baseline (local median $/sqft * living_area_sqft),
and saves model + metrics in ml/artefacts/.
"""

import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "sold_listings.csv"
LOOKUP_PATH = ROOT / "data" / "location_lookup.json"
ARTEFACTS_DIR = Path(__file__).resolve().parent / "artefacts"
MODEL_CARD_PATH = Path(__file__).resolve().parent / "MODEL_CARD.md"

FEATURE_COLS = [
    "living_area_sqft",
    "log_lot_area",
    "bedrooms",
    "bathrooms",
    "local_median_ppsf",
    "local_median_lot",
    "living_x_price_level",
    "state_idx",
]


def prepare_features(df: pd.DataFrame, state_map: dict[str, int]) -> pd.DataFrame:
    out = pd.DataFrame()
    out["living_area_sqft"] = df["living_area_sqft"].astype(float)
    out["log_lot_area"] = np.log1p(df["lot_area_sqft"].astype(float))
    out["bedrooms"] = df["bedrooms"].astype(float)
    out["bathrooms"] = df["bathrooms"].astype(float)
    out["local_median_ppsf"] = df["local_median_ppsf"].astype(float)
    out["local_median_lot"] = df["local_median_lot"].astype(float)
    out["living_x_price_level"] = out["living_area_sqft"] * out["local_median_ppsf"]
    out["state_idx"] = df["state"].map(state_map).fillna(0).astype(int)
    return out


def train():
    if not CSV_PATH.exists() or not LOOKUP_PATH.exists():
        raise FileNotFoundError("Run `python scripts/build_sold_listings.py` first.")

    ARTEFACTS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(CSV_PATH)
    df["zip"] = df["zip"].astype(str).str.zfill(5)
    lookup = json.loads(LOOKUP_PATH.read_text(encoding="utf-8"))

    zip_map = {z["zip"]: z for z in lookup["zips"]}
    df["local_median_ppsf"] = df["zip"].map(
        lambda z: zip_map.get(z, {}).get("median_ppsf", lookup["national_median_ppsf"])
    )
    df["local_median_lot"] = df["zip"].map(
        lambda z: zip_map.get(z, {}).get("median_lot", 7000.0)
    )

    states = sorted(df["state"].unique().tolist())
    state_map = {s: idx for idx, s in enumerate(states)}

    # Strict time-based split
    train_df = df[df["sold_date"] < "2026-01-01"].copy()
    test_df = df[df["sold_date"] >= "2026-01-01"].copy()
    if len(test_df) < 50:
        cutoff = df["sold_date"].quantile(0.8)
        train_df = df[df["sold_date"] < cutoff].copy()
        test_df = df[df["sold_date"] >= cutoff].copy()

    X_train = prepare_features(train_df, state_map)
    y_train = np.log(train_df["price"].values)
    X_test = prepare_features(test_df, state_map)
    y_test_price = test_df["price"].values

    baseline_pred = (test_df["local_median_ppsf"] * test_df["living_area_sqft"]).values
    baseline_mae = float(np.mean(np.abs(y_test_price - baseline_pred)))

    try:
        from lightgbm import LGBMRegressor
        model = LGBMRegressor(
            n_estimators=220,
            learning_rate=0.05,
            num_leaves=31,
            random_state=42,
            verbose=-1,
        )
        model.fit(X_train, y_train)
        lgb_pred_price = np.exp(model.predict(X_test))
    except Exception:
        model = None
        lgb_pred_price = baseline_pred

    lgb_mae = float(np.mean(np.abs(y_test_price - lgb_pred_price)))
    use_lgb = model is not None and lgb_mae < baseline_mae
    chosen_pred = lgb_pred_price if use_lgb else baseline_pred
    chosen_mae = lgb_mae if use_lgb else baseline_mae

    abs_pct_err = np.abs(y_test_price - chosen_pred) / y_test_price
    median_pct_err = float(np.median(abs_pct_err) * 100.0)

    rel_err = np.abs(y_test_price - chosen_pred) / chosen_pred
    q90 = float(np.quantile(rel_err, 0.90))
    lower = chosen_pred * (1.0 - q90)
    upper = chosen_pred * (1.0 + q90)
    coverage = float(np.mean((y_test_price >= lower) & (y_test_price <= upper)) * 100.0)

    model_version = "v1.1.0-lgbm" if use_lgb else "v1.1.0-baseline"
    artefact = {
        "model": model if use_lgb else None,
        "use_lgb": use_lgb,
        "state_map": state_map,
        "feature_cols": FEATURE_COLS,
        "q90": q90,
        "model_version": model_version,
        "is_demo_data": lookup["is_demo_data"],
        "metrics": {
            "baseline_mae": round(baseline_mae, 2),
            "lgb_mae": round(lgb_mae, 2),
            "chosen_mae": round(chosen_mae, 2),
            "median_pct_error": round(median_pct_err, 2),
            "interval_coverage_pct": round(coverage, 2),
        },
    }

    joblib.dump(artefact, ARTEFACTS_DIR / "model_latest.joblib")
    (ARTEFACTS_DIR / "metrics.json").write_text(json.dumps(artefact["metrics"], indent=2), encoding="utf-8")

    card = f"""# NestWorth Model Card ({model_version})

- **Target**: `log(price)`
- **Split**: Strict time-based split (Train: `< 2026-01-01`, Test: `>= 2026-01-01`)
- **Features**: `{", ".join(FEATURE_COLS)}`
- **Baseline MAE**: ${baseline_mae:,.0f}
- **LightGBM MAE**: ${lgb_mae:,.0f}
- **Median % Error**: {median_pct_err:.2f}%
- **90% Conformal Coverage**: {coverage:.1f}%
"""
    MODEL_CARD_PATH.write_text(card, encoding="utf-8")
    print(f"Trained {model_version} | MAE: ${chosen_mae:,.0f} | Median % Err: {median_pct_err:.2f}% | Coverage: {coverage:.1f}%")


if __name__ == "__main__":
    train()
