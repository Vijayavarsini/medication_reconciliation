import csv
import os
import sys
from datetime import datetime

from pymongo import MongoClient

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.config import MONGO_DB_NAME, MONGO_URL


def load_subject_hadm_pairs(csv_path: str):
    pairs = []
    seen = set()

    with open(csv_path, mode="r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            subject_id = row.get("subject_id")
            hadm_id = row.get("hadm_id")
            if not subject_id or not hadm_id:
                continue

            key = (int(subject_id), int(hadm_id))
            if key in seen:
                continue
            seen.add(key)
            pairs.append(key)

    return pairs


def main():
    repo_root = os.path.dirname(ROOT_DIR)
    admissions_csv = os.path.join(repo_root, "data", "raw", "admissions.csv")

    if not os.path.exists(admissions_csv):
        print(f"Admissions CSV not found: {admissions_csv}")
        return 1

    pairs = load_subject_hadm_pairs(admissions_csv)
    if not pairs:
        print("No subject_id/hadm_id pairs found in admissions CSV")
        return 1

    client = MongoClient(MONGO_URL)
    db = client[MONGO_DB_NAME]
    users = db["users"]

    users.create_index(
        [("role", 1), ("subject_id", 1), ("hadm_id", 1)],
        unique=True,
        partialFilterExpression={
            "role": "patient",
            "subject_id": {"$exists": True},
            "hadm_id": {"$exists": True},
        },
        name="uniq_patient_subject_hadm",
    )
    users.create_index(
        [("role", 1), ("subject_id", 1)],
        name="idx_patient_subject",
    )

    patient_users = list(
        users.find(
            {
                "role": "patient",
                "$or": [
                    {"subject_id": {"$exists": False}},
                    {"hadm_id": {"$exists": False}},
                    {"subject_id": None},
                    {"hadm_id": None},
                ],
            }
        ).sort("username", 1)
    )

    if not patient_users:
        print("No patient users require backfill")
        return 0

    print(f"Backfilling {len(patient_users)} patient users")
    updates = 0

    for index, user in enumerate(patient_users):
        subject_id, hadm_id = pairs[index % len(pairs)]
        users.update_one(
            {"_id": user["_id"]},
            {
                "$set": {
                    "subject_id": int(subject_id),
                    "hadm_id": int(hadm_id),
                    "updated_at": datetime.utcnow(),
                }
            },
        )
        updates += 1

    print(f"Backfilled {updates} patient users with subject_id/hadm_id")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
