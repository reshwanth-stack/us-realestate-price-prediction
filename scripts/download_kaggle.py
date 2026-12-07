"""
Download 'ahmedshahriarsakib/usa-real-estate-dataset' from Kaggle into data/raw/kaggle/.
Requires ~/.kaggle/kaggle.json. Never fabricates or silently substitutes data.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_KAGGLE_DIR = ROOT / "data" / "raw" / "kaggle"
KAGGLE_JSON = Path.home() / ".kaggle" / "kaggle.json"


def main():
    if not KAGGLE_JSON.exists():
        print(
            "\n[ERROR] Kaggle credentials not found at ~/.kaggle/kaggle.json\n"
            "Follow these steps to set up Kaggle API access:\n"
            "  1. Log in to https://www.kaggle.com -> Account -> API -> 'Create New Token'.\n"
            "  2. Save the downloaded kaggle.json file to:\n"
            f"     {KAGGLE_JSON}\n"
            "  3. On macOS/Linux, run: chmod 600 ~/.kaggle/kaggle.json\n"
            "  4. Re-run: npm run data:download\n",
            file=sys.stderr,
        )
        sys.exit(1)

    RAW_KAGGLE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi

        api = KaggleApi()
        api.authenticate()
        print("Downloading ahmedshahriarsakib/usa-real-estate-dataset...")
        api.dataset_download_files(
            "ahmedshahriarsakib/usa-real-estate-dataset",
            path=str(RAW_KAGGLE_DIR),
            unzip=True,
        )
        csvs = list(RAW_KAGGLE_DIR.glob("*.csv"))
        if not csvs:
            raise RuntimeError("Download completed but no CSV files were found.")
        print(f"Downloaded and unzipped: {[c.name for c in csvs]}")
    except Exception as exc:
        print(
            f"\n[ERROR] Kaggle download failed: {exc}\n"
            "Please verify your ~/.kaggle/kaggle.json token and internet connection, then retry.\n",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
