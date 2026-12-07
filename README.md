# NestWorth — Know what a home is worth

A clean, light-theme-first US Home Value Terminal (**Next.js App Router + TypeScript + Tailwind CSS + Recharts + Framer Motion** frontend, **Python + FastAPI + LightGBM** backend).

## Kaggle Data Setup (Real US Housing Data)
1. Log in to [kaggle.com](https://www.kaggle.com) → **Account** → **API** → **Create New Token** to download `kaggle.json`.
2. Place `kaggle.json` at:
   - **Windows**: `C:\Users\<YourUser>\.kaggle\kaggle.json`
   - **macOS / Linux**: `~/.kaggle/kaggle.json` (then run `chmod 600 ~/.kaggle/kaggle.json`)
3. Install `kaggle` (`pip install kaggle`) and run the full data + training pipeline:
   ```bash
   npm run data:all
   ```
   This runs `data:download` → `data:prepare` (GeoNames 51-state `locations.csv` + cleaned `sold_listings.csv`) → `data:coverage` → `train`.

## Running the App
```bash
npm run dev
```
Open **[http://localhost:3000](http://localhost:3000)** (Frontend) and **[http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)** (Backend).
