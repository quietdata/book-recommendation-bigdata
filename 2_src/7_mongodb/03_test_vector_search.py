
"""Read-only smoke test for the MongoDB Atlas Vector Search index."""

import math
import os

from pymongo import MongoClient
from pymongo.server_api import ServerApi


DATABASE_NAME = "book_recommendation_db"
COLLECTION_NAME = "books_sample"
INDEX_NAME = "books_sample_vector_index"
EMBEDDING_DIMENSIONS = 768
RESULT_LIMIT = 5


def main():
    """Find a known book using its stored embedding."""
    uri = os.environ.get("MONGODB_URI")

    if not uri:
        raise RuntimeError("MONGODB_URI is not configured.")

    client = MongoClient(
        uri,
        server_api=ServerApi("1"),
        serverSelectionTimeoutMS=10000,
    )

    try:
        client.admin.command("ping")
        collection = client[DATABASE_NAME][COLLECTION_NAME]

        # Read one existing book and its stored embedding.
        reference = collection.find_one(
            {"embedding": {"$exists": True}},
            {"_id": 1, "title": 1, "author": 1, "embedding": 1},
        )

        if reference is None:
            raise RuntimeError("No reference book with an embedding was found.")

        vector = reference.get("embedding")

        if not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSIONS:
            raise ValueError("Invalid reference embedding dimensions.")

        if not all(
            type(value) in (int, float) and math.isfinite(value)
            for value in vector
        ):
            raise ValueError("Invalid reference embedding values.")

        print("MongoDB Atlas connection: SUCCESS")
        print("Reference ISBN:", reference["_id"])
        print("Reference title:", reference.get("title", "Unknown"))
        print("Reference author:", reference.get("author", "Unknown"))
        print()

        # Search the Atlas index using the existing embedding.
        pipeline = [
            {
                "$vectorSearch": {
                    "index": INDEX_NAME,
                    "path": "embedding",
                    "queryVector": vector,
                    "numCandidates": 100,
                    "limit": RESULT_LIMIT,
                }
            },
            {
                "$project": {
                    "_id": 1,
                    "title": 1,
                    "author": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]

        results = list(collection.aggregate(pipeline))

        print("VECTOR SEARCH RESULTS")
        print("-" * 60)

        for rank, book in enumerate(results, start=1):
            print(f"{rank}. {book.get('title', 'Unknown')}")
            print(f"   ISBN: {book['_id']}")
            print(f"   Author: {book.get('author', 'Unknown')}")
            print(f"   Score: {book['score']:.6f}")

        if len(results) != RESULT_LIMIT:
            raise RuntimeError("Unexpected number of search results.")

        if results[0]["_id"] != reference["_id"]:
            raise RuntimeError("Reference book was not ranked first.")

        if not 0.99 <= results[0]["score"] <= 1.0:
            raise RuntimeError("Unexpected self-search score.")

        print()
        print("VECTOR SEARCH TEST: PASSED")

    finally:
        client.close()


if __name__ == "__main__":
    main()
