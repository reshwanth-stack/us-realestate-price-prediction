# NestWorth Model Card (v1.1.0-baseline)

- **Target**: `log(price)`
- **Split**: Strict time-based split (Train: `< 2026-01-01`, Test: `>= 2026-01-01`)
- **Features**: `living_area_sqft, log_lot_area, bedrooms, bathrooms, local_median_ppsf, local_median_lot, living_x_price_level, state_idx`
- **Baseline MAE**: $33,259
- **LightGBM MAE**: $40,566
- **Median % Error**: 5.27%
- **90% Conformal Coverage**: 89.9%
