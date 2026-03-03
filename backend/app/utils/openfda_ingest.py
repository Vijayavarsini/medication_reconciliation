import json
import time
import requests
from pathlib import Path

# -----------------------------
# Config
# -----------------------------
OPENFDA_BASE_URL = "https://api.fda.gov/drug/label.json"
OUTPUT_PATH = Path(
    "backend/app/data/drug_knowledge/drug_interactions.json"
)

# Example drugs to ingest (start small)
DRUGS_TO_FETCH = [
    "heparin",
    "warfarin",
    "insulin",
    "aspirin",
    "ibuprofen",
    "metoprolol"
]


def fetch_drug_data(drug_name: str, limit: int = 1):
    """Fetch drug label data from OpenFDA"""
    params = {
        "search": f"openfda.generic_name:{drug_name}",
        "limit": limit
    }
    response = requests.get(OPENFDA_BASE_URL, params=params, timeout=10)
    response.raise_for_status()
    return response.json()


def extract_interactions(drug_json: dict):
    """Extract interaction + warning info safely"""
    results = drug_json.get("results", [])
    if not results:
        return []

    record = results[0]

    interactions = record.get("drug_interactions", [])
    warnings = record.get("warnings", [])

    return {
        "drug_interactions": interactions,
        "warnings": warnings
    }


def ingest_openfda():
    knowledge_base = {}

    for drug in DRUGS_TO_FETCH:
        try:
            print(f"Ingesting {drug}...")
            raw = fetch_drug_data(drug)
            extracted = extract_interactions(raw)

            knowledge_base[drug.upper()] = extracted

            time.sleep(0.5)  # polite rate limiting

        except Exception as e:
            print(f"Failed for {drug}: {e}")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(knowledge_base, f, indent=2)

    print("✅ OpenFDA ingestion complete.")


if __name__ == "__main__":
    ingest_openfda()