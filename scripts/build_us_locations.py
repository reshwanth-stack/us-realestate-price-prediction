"""
Build backend/data/us_locations.csv (zip, city, state, county, lat, lon).

Usage:
  python scripts/build_us_locations.py          # Uses GeoNames US.zip if --download is passed,
                                                # or builds a clean 50-state + DC reference CSV.
  python scripts/build_us_locations.py --download
"""

import argparse
import csv
import io
import urllib.request
import zipfile
from pathlib import Path

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "backend" / "data" / "us_locations.csv"
GEONAMES_URL = "https://download.geonames.org/export/zip/US.zip"

# Representative cities/ZIPs across all 50 states + DC for immediate offline readiness
SEED_LOCATIONS = [
    ("35203", "Birmingham", "AL", "Jefferson", 33.5186, -86.8104),
    ("99501", "Anchorage", "AK", "Anchorage", 61.2181, -149.9003),
    ("85004", "Phoenix", "AZ", "Maricopa", 33.4484, -112.0740),
    ("72201", "Little Rock", "AR", "Pulaski", 34.7465, -92.2896),
    ("90012", "Los Angeles", "CA", "Los Angeles", 34.0522, -118.2437),
    ("94102", "San Francisco", "CA", "San Francisco", 37.7749, -122.4194),
    ("92101", "San Diego", "CA", "San Diego", 32.7157, -117.1611),
    ("80202", "Denver", "CO", "Denver", 39.7392, -104.9903),
    ("06103", "Hartford", "CT", "Hartford", 41.7658, -72.6734),
    ("19801", "Wilmington", "DE", "New Castle", 39.7447, -75.5484),
    ("20001", "Washington", "DC", "District of Columbia", 38.9072, -77.0369),
    ("33131", "Miami", "FL", "Miami-Dade", 25.7617, -80.1918),
    ("33602", "Tampa", "FL", "Hillsborough", 27.9506, -82.4572),
    ("30303", "Atlanta", "GA", "Fulton", 33.7490, -84.3880),
    ("96813", "Honolulu", "HI", "Honolulu", 21.3069, -157.8583),
    ("83702", "Boise", "ID", "Ada", 43.6150, -116.2023),
    ("60601", "Chicago", "IL", "Cook", 41.8781, -87.6298),
    ("46204", "Indianapolis", "IN", "Marion", 39.7684, -86.1581),
    ("50309", "Des Moines", "IA", "Polk", 41.5868, -93.6250),
    ("67202", "Wichita", "KS", "Sedgwick", 37.6872, -97.3301),
    ("40202", "Louisville", "KY", "Jefferson", 38.2527, -85.7585),
    ("70112", "New Orleans", "LA", "Orleans", 29.9511, -90.0715),
    ("04101", "Portland", "ME", "Cumberland", 43.6591, -70.2568),
    ("21201", "Baltimore", "MD", "Baltimore City", 39.2904, -76.6122),
    ("02108", "Boston", "MA", "Suffolk", 42.3601, -71.0589),
    ("48226", "Detroit", "MI", "Wayne", 42.3314, -83.0458),
    ("55401", "Minneapolis", "MN", "Hennepin", 44.9778, -93.2650),
    ("39201", "Jackson", "MS", "Hinds", 32.2988, -90.1848),
    ("63101", "St. Louis", "MO", "St. Louis City", 38.6270, -90.1994),
    ("59101", "Billings", "MT", "Yellowstone", 45.7833, -108.5007),
    ("68102", "Omaha", "NE", "Douglas", 41.2565, -95.9345),
    ("89101", "Las Vegas", "NV", "Clark", 36.1699, -115.1398),
    ("03101", "Manchester", "NH", "Hillsborough", 42.9956, -71.4548),
    ("07102", "Newark", "NJ", "Essex", 40.7357, -74.1724),
    ("87102", "Albuquerque", "NM", "Bernalillo", 35.0844, -106.6504),
    ("10001", "New York", "NY", "New York", 40.7128, -74.0060),
    ("12207", "Albany", "NY", "Albany", 42.6526, -73.7562),
    ("28202", "Charlotte", "NC", "Mecklenburg", 35.2271, -80.8431),
    ("58102", "Fargo", "ND", "Cass", 46.8772, -96.7898),
    ("43215", "Columbus", "OH", "Franklin", 39.9612, -82.9988),
    ("73102", "Oklahoma City", "OK", "Oklahoma", 35.4676, -97.5164),
    ("97204", "Portland", "OR", "Multnomah", 45.5152, -122.6784),
    ("19107", "Philadelphia", "PA", "Philadelphia", 39.9526, -75.1652),
    ("02903", "Providence", "RI", "Providence", 41.8240, -71.4128),
    ("29201", "Columbia", "SC", "Richland", 34.0007, -81.0348),
    ("57104", "Sioux Falls", "SD", "Minnehaha", 43.5446, -96.7311),
    ("37201", "Nashville", "TN", "Davidson", 36.1627, -86.7816),
    ("78704", "Austin", "TX", "Travis", 30.2500, -97.7500),
    ("78701", "Austin", "TX", "Travis", 30.2672, -97.7431),
    ("75201", "Dallas", "TX", "Dallas", 32.7767, -96.7970),
    ("77002", "Houston", "TX", "Harris", 29.7604, -95.3698),
    ("84101", "Salt Lake City", "UT", "Salt Lake", 40.7608, -111.8910),
    ("05401", "Burlington", "VT", "Chittenden", 44.4759, -73.2121),
    ("23219", "Richmond", "VA", "Richmond City", 37.5407, -77.4360),
    ("98101", "Seattle", "WA", "King", 47.6062, -122.3321),
    ("25301", "Charleston", "WV", "Kanawha", 38.3498, -81.6326),
    ("53202", "Milwaukee", "WI", "Milwaukee", 43.0389, -87.9065),
    ("82001", "Cheyenne", "WY", "Laramie", 41.1400, -104.8202),
]


def build_from_geonames() -> list[tuple]:
    print(f"Downloading {GEONAMES_URL}...")
    req = urllib.request.Request(GEONAMES_URL, headers={"User-Agent": "PropValEstimator/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    rows = []
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        with zf.open("US.txt") as f:
            for line in io.TextIOWrapper(f, encoding="utf-8"):
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 11:
                    continue
                zip_code, city, state_code, county = parts[1], parts[2], parts[4], parts[5]
                try:
                    lat, lon = float(parts[9]), float(parts[10])
                except ValueError:
                    continue
                if zip_code and city and state_code:
                    rows.append((zip_code, city, state_code, county or city, lat, lon))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true", help="Download full GeoNames US postal codes")
    args = parser.parse_args()

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    rows = build_from_geonames() if args.download else SEED_LOCATIONS

    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["zip", "city", "state", "county", "lat", "lon"])
        writer.writerows(rows)

    print(f"Wrote {len(rows)} locations to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
