@echo off
echo === US House Price Estimator Setup (Windows) ===
call npm install
call npm --prefix frontend install
python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r backend\requirements.txt
python scripts\build_us_locations.py
python -m ml.train
echo Setup complete! Run: npm run dev
