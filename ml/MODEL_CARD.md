# NestWorth Model Card (v2.0.0-lgbm)

- **Target**: `log(price)` on advertised `for_sale` listings (not verified final sale prices)
- **Split**: 80/20 train/test (200,018 train / 49,982 test)
- **Baseline MAE**: $327,857 | **RMSE**: $1,047,393 | **R²**: 0.2088
- **LightGBM MAE**: $287,327 | **RMSE**: $901,340 | **R²**: 0.4141 | **MedAE**: $128,943
