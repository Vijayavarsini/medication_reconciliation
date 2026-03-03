from passlib.context import CryptContext
from backend.app.db.database import users_collection

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


async def create_user(username: str, password: str):

    # Check if user already exists
    existing = await users_collection.find_one({"username": username})
    if existing:
        return {"error": "User already exists"}

    hashed_password = pwd_context.hash(password)

    user = {
        "username": username,
        "password": hashed_password
    }

    await users_collection.insert_one(user)

    return {"message": "User created successfully"}