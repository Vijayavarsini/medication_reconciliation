import getpass
import os
import sys
from datetime import datetime

from pymongo import MongoClient

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.auth.security import hash_password
from app.config import MONGO_URL, MONGO_DB_NAME


def main():
    username = os.getenv("BOOTSTRAP_ADMIN_USERNAME") or input("Admin username: ").strip()
    if not username:
        print("Admin username is required")
        return 1

    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    if len(password) < 8:
        print("Password must be at least 8 characters")
        return 1

    client = MongoClient(MONGO_URL)
    db = client[MONGO_DB_NAME]
    users = db["users"]

    existing = users.find_one({"username": username})
    if existing:
        print(f"User '{username}' already exists. No changes made.")
        return 0

    users.insert_one(
        {
            "username": username,
            "password": hash_password(password),
            "role": "admin",
            "approval_status": "approved",
            "approved_by": "bootstrap",
            "approved_at": datetime.utcnow(),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
    )

    print(f"Admin '{username}' created successfully")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())