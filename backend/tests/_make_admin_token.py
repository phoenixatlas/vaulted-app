# Helper: prints a JWT for the admin user (umar.sani@phoenix-atlas.com) for testing only
import asyncio
import os
import sys

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402

load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402
from deps import make_token  # noqa: E402

EMAIL = sys.argv[1] if len(sys.argv) > 1 else "umar.sani@phoenix-atlas.com"


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    u = await db.users.find_one({"email": EMAIL}, {"_id": 0, "id": 1})
    if not u:
        print("NOUSER")
        return
    print(make_token(u["id"]))


asyncio.run(main())
