
import os
import sys

from pymongo import MongoClient
from pymongo.errors import PyMongoError


def main():
    uri = os.environ.get("MONGODB_URI", "").strip()

    if not uri:
        print("ERROR: MONGODB_URI environment variable is not configured.")
        return 1

    if not uri.startswith(("mongodb+srv://", "mongodb://")):
        print("ERROR: MONGODB_URI must be a MongoDB connection URI.")
        return 1

    client = None

    try:
        client = MongoClient(
            uri,
            serverSelectionTimeoutMS=10000,
            connectTimeoutMS=10000,
        )

        client.admin.command("ping")

        database = client["book_recommendation_db"]
        database.command("ping")

        print("SUCCESS: MongoDB Atlas connection established.")
        print("SUCCESS: Target database is accessible.")
        print("Database: book_recommendation_db")

        return 0

    except PyMongoError as exc:
        print(f"ERROR: MongoDB connection failed ({type(exc).__name__}).")
        print("Check network access, credentials, and connection settings.")
        return 1

    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    sys.exit(main())
s