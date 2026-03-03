from datetime import datetime, timedelta
from hashlib import sha256
from typing import Any


def normalize_text(value: str) -> str:
    return " ".join(value.strip().lower().split())


def ensure_source(payload_source: str, expected_source: str) -> None:
    if payload_source != expected_source:
        raise ValueError(f"Invalid source '{payload_source}' for this endpoint")


def build_dedupe_hash(*, patient_id: str, drug_name: str, dosage: str, frequency: str, source: str, timestamp: datetime) -> str:
    day_key = timestamp.strftime("%Y-%m-%d")
    base = "|".join(
        [
            normalize_text(patient_id),
            normalize_text(drug_name),
            normalize_text(dosage),
            normalize_text(frequency),
            normalize_text(source),
            day_key,
        ]
    )
    return sha256(base.encode("utf-8")).hexdigest()


def build_medication_document(payload: dict[str, Any], expected_source: str) -> dict[str, Any]:
    ensure_source(payload["source"], expected_source)

    timestamp = payload["timestamp"]
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(timestamp)

    document = {
        "drug_name": payload["drug_name"].strip(),
        "dosage": payload["dosage"].strip(),
        "frequency": payload["frequency"].strip(),
        "source": expected_source,
        "timestamp": timestamp,
        "patient_id": payload["patient_id"].strip(),
        "normalized": {
            "drug_name": normalize_text(payload["drug_name"]),
            "dosage": normalize_text(payload["dosage"]),
            "frequency": normalize_text(payload["frequency"]),
        },
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }

    document["dedupe_hash"] = build_dedupe_hash(
        patient_id=document["patient_id"],
        drug_name=document["drug_name"],
        dosage=document["dosage"],
        frequency=document["frequency"],
        source=document["source"],
        timestamp=document["timestamp"],
    )

    return document


async def upsert_medication(payload: dict[str, Any], expected_source: str, collection) -> tuple[bool, dict[str, Any]]:
    document = build_medication_document(payload, expected_source)

    result = await collection.update_one(
        {"dedupe_hash": document["dedupe_hash"]},
        {
            "$setOnInsert": document,
            "$set": {"updated_at": datetime.utcnow()},
        },
        upsert=True,
    )

    day_start = datetime(document["timestamp"].year, document["timestamp"].month, document["timestamp"].day)
    day_end = day_start + timedelta(days=1)

    if result.upserted_id:
        return True, {
            "inserted": True,
            "duplicate": False,
            "collection": collection.name,
            "dedupe_hash": document["dedupe_hash"],
            "patient_id": document["patient_id"],
            "source": expected_source,
            "timestamp": document["timestamp"],
        }

    existing = await collection.find_one(
        {
            "dedupe_hash": document["dedupe_hash"],
            "timestamp": {"$gte": day_start, "$lt": day_end},
        },
        {"_id": 0, "dedupe_hash": 1, "patient_id": 1, "timestamp": 1, "source": 1},
    )

    return False, {
        "inserted": False,
        "duplicate": True,
        "collection": collection.name,
        "dedupe_hash": document["dedupe_hash"],
        "existing": existing,
    }
