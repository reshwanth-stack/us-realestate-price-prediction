#!/usr/bin/env bash
set -e
echo "=== US House Price Estimator Setup (macOS/Linux) ==="
npm install
npm --prefix frontend install
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
python scripts/build_us_locations.py
python -m ml.train
echo "Setup complete! Run: npm run dev"
