import asyncio
import os
import sys

sys.path.append(os.getcwd())

from motor.motor_asyncio import AsyncIOMotorClient
from backend.app.config import MONGO_URL, MONGO_DB_NAME

async def check():
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[MONGO_DB_NAME]
    coll = db["users"]
    
    users = await coll.find({}, {"username": 1, "role": 1}).to_list(100)
    print("Users in DB:")
    for u in users:
        print(f"username: {u.get('username')}, role: {u.get('role')}")

if __name__ == "__main__":
    asyncio.run(check())
