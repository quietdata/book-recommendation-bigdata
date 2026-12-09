
"""Search real books in MongoDB Atlas using multilingual E5-base."""

import math
import os

from pymongo import MongoClient
from pymongo.server_api import ServerApi
from sentence_transformers import SentenceTransformer


DATABASE_NAME = "book_recommendation_db"
COLLECTION_NAME = "books_sample"
INDEX_NAME = "books_sample_vector_index"

MODEL_NAME = "intfloat/multilingual-e5-base"
EMBEDDING_DIMENSIONS = 768

RESULT_LIMIT = 5
NUM_CANDIDATES = 100
MAX_QUERY_LENGTH = 1000


def validate_query(query):
    """Validate a natural-language search query."""
    if not isinstance(query, str):
        raise ValueError("Query must be a string.")

    query = query.strip()

    if not query:
        raise ValueError("Query cannot be empty.")

    if len(query) > MAX_QUERY_LENGTH:
        raise ValueError("Query is too long.")

    return query


def validate_filter(value, field_name):
    """Validate an optional exact-match filter."""
    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")

    value = value.strip()

    if not value:
        return None

    if len(value) > 200:
        raise ValueError(f"{field_name} is too long.")

    return value


def build_filter(category=None, author=None):
    """Build optional MongoDB Vector Search pre-filters."""
    conditions = []

    if category is not None:
        conditions.append({"categories": category})

    if author is not None:
        conditions.append({"author": author})

    if not conditions:
        return None

    if len(conditions) == 1:
        return conditions[0]

    return {"$and": conditions}


def encode_query(model, query):
    """Generate an L2-normalized E5-base query embedding."""
    vector = model.encode(
        "query: " + query,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    if vector.shape != (EMBEDDING_DIMENSIONS,):
        raise ValueError("Unexpected query embedding dimensions.")

    if not all(math.isfinite(float(value)) for value in vector):
        raise ValueError("Query embedding contains invalid values.")

    norm = math.sqrt(sum(float(value) ** 2 for value in vector))

    if abs(norm - 1.0) >= 1e-5:
        raise ValueError("Query embedding is not normalized.")

    return vector.tolist()


def search_books(collection, query_vector, category=None, author=None):
    """Retrieve the five nearest books from MongoDB Atlas."""
    vector_search = {
        "index": INDEX_NAME,
        "path": "embedding",
        "queryVector": query_vector,
        "numCandidates": NUM_CANDIDATES,
        "limit": RESULT_LIMIT,
    }

    search_filter = build_filter(category, author)

    if search_filter is not None:
        vector_search["filter"] = search_filter

    pipeline = [
        {"$vectorSearch": vector_search},
        {
            "$project": {
                "_id": 1,
                "isbn": 1,
                "title": 1,
                "author": 1,
                "categories": 1,
                "vectorization_strategy": 1,
                "description_used": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
    ]

    return list(collection.aggregate(pipeline))


def print_results(results):
    """Display search results without inventing book metadata."""
    print()
    print("BOOK RECOMMENDATIONS")
    print("=" * 65)

    if not results:
        print("No matching books found.")
        return

    for rank, book in enumerate(results, start=1):
        print(f"{rank}. {book.get('title', 'Unknown title')}")
        print(f"   ISBN: {book.get('isbn', book['_id'])}")
        print(f"   Author: {book.get('author', 'Unknown author')}")
        print(f"   Categories: {book.get('categories', [])}")
        print(f"   Strategy: {book.get('vectorization_strategy', 'Unknown')}")
        print(f"   Score: {book['score']:.6f}")
        print("-" * 65)

    print(f"Results returned: {len(results)}")


def main():
    """Run an interactive, read-only recommendation search."""
    print("BOOK RECOMMENDATION — E5-base + MongoDB Atlas")
    print()

    query = validate_query(input("Describe the book you want: "))
    category = validate_filter(
        input("Category filter (optional, press Enter to skip): "),
        "Category",
    )
    author = validate_filter(
        input("Author filter (optional, press Enter to skip): "),
        "Author",
    )

    uri = os.environ.get("MONGODB_URI")

    if not uri:
        raise RuntimeError("MONGODB_URI is not configured.")

    print()
    print("Loading multilingual E5-base...")

    model = SentenceTransformer(MODEL_NAME)

    if model.get_embedding_dimension() != EMBEDDING_DIMENSIONS:
        raise RuntimeError("Unexpected model embedding dimensions.")

    query_vector = encode_query(model, query)

    print("Query embedding: VALIDATED")
    print("Connecting to MongoDB Atlas...")

    client = MongoClient(
        uri,
        server_api=ServerApi("1"),
        serverSelectionTimeoutMS=10000,
    )

    try:
        client.admin.command("ping")

        collection = client[DATABASE_NAME][COLLECTION_NAME]

        results = search_books(
            collection,
            query_vector,
            category=category,
            author=author,
        )

        print("MongoDB Atlas connection: SUCCESS")
        print_results(results)

    finally:
        client.close()


if __name__ == "__main__":
    main()
