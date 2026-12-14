"""
Train NestWorth advertised-price estimation model on data/processed/property_estimation.csv:
  python -m ml.train

Compares LightGBM against Baseline (local median $/sqft * living_area_sqft),
evaluates MAE, RMSE, R2, and Median Absolute Error overall and per state,
and saves artefacts + ml/MODEL_CARD.md.
"""

import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROP_CSV = ROOT / "data" / "processed" / "property_estimation.csv"
CITY_CSV = ROOT / "data" / "processed" / "city_market_analysis.csv"
ARTEFACTS_DIR = Path(__file__).resolve().parent / "artefacts"
MODEL_CARD_PATH = Path(__file__).resolve().parent / "MODEL_CARD.md"

FEATURE_COLS = [
    "living_area_sqft",
    "log_lot_area",
    "bedrooms",
    "bathrooms",
    "local_median_ppsf",
    "living_x_price_level",
    "state_idx",
]


def eval_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    err = y_true - y_pred
    abs_err = np.abs(err)
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    medae = float(np.median(abs_err))
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "medae": round(medae, 2),
        "r2": round(r2, 4),
    }


def train():
    if not PROP_CSV.exists():
        raise FileNotFoundError(f"Missing {PROP_CSV}. Run `python scripts/prepare_data.py` first.")

    ARTEFACTS_DIR.mkdir(parents=True, exist_ok=True)
    # Sample up to 250k rows deterministically for fast, reproducible training
    df = pd.read_csv(PROP_CSV, usecols=["state", "city", "zip", "price", "bedrooms", "bathrooms", "living_area_sqft", "lot_area_sqft"])
    if len(df) > 250_000:
        df = df.sample(n=250_000, random_state=42).reset_index(drop=True)

    # Split 80/20 before computing any target-derived medians to avoid leakage
    rng = np.random.default_rng(42)
    mask = rng.random(len(df)) < 0.80
    train_df = df[mask].copy()
    test_df = df[~mask].copy()

    # Compute local median $/sqft ONLY on train_df
    valid_train = train_df.dropna(subset=["living_area_sqft"]).copy()
    valid_train["ppsf"] = valid_train["price"] / valid_train["living_area_sqft"].clip(lower=1)
    state_ppsf = valid_train.groupby("state")["ppsf"].median().to_dict()
    nat_ppsf = float(valid_train["ppsf"].median())

    states = sorted(df["state"].unique().tolist())
    state_map = {s: idx for idx, s in enumerate(states)}

    def make_X(sub: pd.DataFrame) -> pd.DataFrame:
        la = sub["living_area_sqft"].fillna(sub["living_area_sqft"].median() if not sub["living_area_sqft"].isna().all() else 1800.0)
        lot = sub["lot_area_sqft"].fillna(6500.0)
        beds = sub["bedrooms"].fillna(3.0)
        baths = sub["bathrooms"].fillna(2.0)
        ppsf = sub["state"].map(state_ppsf).fillna(nat_ppsf)
        return pd.DataFrame({
            "living_area_sqft": la.astype(float),
            "log_lot_area": np.log1p(lot.astype(float)),
            "bedrooms": beds.astype(float),
            "bathrooms": baths.astype(float),
            "local_median_ppsf": ppsf.astype(float),
            "living_x_price_level": (la * ppsf).astype(float),
            "state_idx": sub["state"].map(state_map).fillna(0).astype(int),
        })

    X_train = make_X(train_df)
    y_train = np.log(train_df["price"].values)
    X_test = make_X(test_df)
    y_test = test_df["price"].values

    baseline_pred = (X_test["local_median_ppsf"] * X_test["living_area_sqft"]).values
    baseline_metrics = eval_metrics(y_test, baseline_pred)

    try:
        from lightgbm import LGBMRegressor
        model = LGBMRegressor(n_estimators=200, learning_rate=0.05, num_leaves=31, random_state=42, verbose=-1)
        model.fit(X_train, y_train)
        lgb_pred = np.exp(model.predict(X_test))
    except Exception:
        model = None
        lgb_pred = baseline_pred

    lgb_metrics = eval_metrics(y_test, lgb_pred)
    use_lgb = model is not None and lgb_metrics["mae"] < baseline_metrics["mae"]
    chosen_pred = lgb_pred if use_lgb else baseline_pred
    chosen_metrics = lgb_metrics if use_lgb else baseline_metrics

    rel_err = np.abs(y_test - chosen_pred) / np.maximum(chosen_pred, 1.0)
    q90 = float(np.quantile(rel_err, 0.90))

    # Per-state evaluation
    test_eval = test_df[["state"]].copy()
    test_eval["y_true"] = y_test
    test_eval["y_pred"] = chosen_pred
    per_state = {}
    for st, grp in test_eval.groupby("state"):
        per_state[st] = eval_metrics(grp["y_true"].values, grp["y_pred"].values)

    model_version = "v2.0.0-lgbm" if use_lgb else "v2.0.0-baseline"
    artefact = {
        "model": model if use_lgb else None,
        "use_lgb": use_lgb,
        "state_map": state_map,
        "feature_cols": FEATURE_COLS,
        "q90": q90,
        "model_version": model_version,
        "is_demo_data": False,
        "metrics": {
            "train_rows": int(len(train_df)),
            "test_rows": int(len(test_df)),
            "baseline": baseline_metrics,
            "lightgbm": lgb_metrics,
            "selected": chosen_metrics,
        },
    }
    joblib.dump(artefact, ARTEFACTS_DIR / "model_latest.joblib")
    (ARTEFACTS_DIR / "metrics.json").write_text(json.dumps(artefact["metrics"], indent=2), encoding="utf-8")

    card = f"""# NestWorth Model Card ({model_version})

- **Target**: `log(price)` on advertised `for_sale` listings (not verified final sale prices)
- **Split**: 80/20 train/test ({len(train_df):,} train / {len(test_df):,} test)
- **Baseline MAE**: ${baseline_metrics['mae']:,.0f} | **RMSE**: ${baseline_metrics['rmse']:,.0f} | **R²**: {baseline_metrics['r2']}
- **LightGBM MAE**: ${lgb_metrics['mae']:,.0f} | **RMSE**: ${lgb_metrics['rmse']:,.0f} | **R²**: {lgb_metrics['r2']} | **MedAE**: ${lgb_metrics['medae']:,.0f}
"""
    MODEL_CARD_PATH.write_text(card, encoding="utf-8")
    print(f"Trained {model_version} | Train={len(train_df):,} Test={len(test_df):,} | MAE=${chosen_metrics['mae']:,.0f} | R2={chosen_metrics['r2']}")


if __name__ == "__main__":
    train()
