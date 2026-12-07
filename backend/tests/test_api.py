from fastapi.testclient import TestClient
from backend.app.main import app


def test_all_51_jurisdictions_present():
    with TestClient(app) as client:
        states = client.get("/api/v1/states").json()
        assert len(states) == 51
        mo = client.get("/api/v1/market-overview?state=ALL").json()
        assert len(mo["states"]) == 51
        assert mo["kpis"]["states_covered"] == 51


def test_state_city_zip_autofill_and_estimate():
    with TestClient(app) as client:
        zips = client.get("/api/v1/zips?state=TX&city=Austin").json()
        assert len(zips) >= 1
        assert zips[0]["count"] >= zips[-1]["count"]

        payload = {
            "state": "TX",
            "city": "Austin",
            "zip": zips[0]["zip"],
            "bedrooms": 3,
            "bathrooms": 2.5,
            "living_area_sqft": 2100,
            "lot_area_sqft": 6500,
        }
        est = client.post("/api/v1/estimate", json=payload)
        assert est.status_code == 200
        assert est.json()["estimated_price"] > 0

        sim = client.post("/api/v1/similar-homes", json=payload)
        assert sim.status_code == 200
        assert len(sim.json()["comps"]) >= 5
