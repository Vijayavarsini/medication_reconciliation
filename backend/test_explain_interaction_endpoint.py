import requests
import json

def test_explain_interaction_doctor():
    payload = {"drug1": "warfarin", "drug2": "aspirin", "role": "doctor"}
    r = requests.post("http://127.0.0.1:8000/alerts/explain-interaction", json=payload, timeout=15)
    assert r.status_code == 200
    data = r.json()
    assert data["role"] == "doctor"
    assert "bleeding" in data["explanation"].lower() or "risk" in data["explanation"].lower()

def test_explain_interaction_pharmacist():
    payload = {"drug1": "warfarin", "drug2": "aspirin", "role": "pharmacist"}
    r = requests.post("http://127.0.0.1:8000/alerts/explain-interaction", json=payload, timeout=15)
    assert r.status_code == 200
    data = r.json()
    assert data["role"] == "pharmacist"
    assert len(data["explanation"]) < 300
    assert "bleeding" in data["explanation"].lower() or "risk" in data["explanation"].lower()

def test_explain_interaction_no_data():
    payload = {"drug1": "foo", "drug2": "bar", "role": "doctor"}
    r = requests.post("http://127.0.0.1:8000/alerts/explain-interaction", json=payload, timeout=15)
    assert r.status_code == 200
    data = r.json()
    assert "no interaction data" in data["explanation"].lower()
