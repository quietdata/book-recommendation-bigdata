
"""Safely import the validated 100-book E5-base sample into MongoDB Atlas."""

import hashlib
import json
import math
import os
from pathlib import Path

from pymongo import MongoClient, ReplaceOne
from pymongo.server_api import ServerApi


DATABASE_NAME = "book_recommendation_db"
COLLECTION_NAME = "books_sample"
MODEL_NAME = "intfloat/multilingual-e5-base"
EXPECTED_BOOK_COUNT = 100
EMBEDDING_DIMENSIONS = 768
EXPECTED_SHA256 = (
    "5fddf06b9a511b7b25818cc9ce310a6cf57217bc5d6c6091a1776a348c7317e2"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = (
    PROJECT_ROOT / "1_data" / "intermediate" / "books_sample_embedded.json"
)


def load_and_validate_books():
    """Verify the original embedding artifact before any database write."""
    if not SOURCE_PATH.is_file():
        raise FileNotFoundError(f"Embedding file not found: {SOURCE_PATH}")

    source_bytes = SOURCE_PATH.read_bytes()
    actual_sha256 = hashlib.sha256(source_bytes).hexdigest()

    if actual_sha256 != EXPECTED_SHA256:
        raise ValueError("Embedding file SHA-256 mismatch.")

    payload = json.loads(source_bytes)

    if payload.get("run_id") != "20261208_195804_099659":
        raise ValueError("Unexpected DataPrep run identifier.")

    if payload.get("model") != MODEL_NAME:
        raise ValueError("Unexpected embedding model.")

    metadata = payload.get("embedding_metadata", {})

    expected_metadata = {
        "model": MODEL_NAME,
        "dimensions": EMBEDDING_DIMENSIONS,
        "max_tokens": 512,
        "normalized": True,
        "similarity_metric": "cosine",
        "data_type": "float32",
    }

    for key, expected_value in expected_metadata.items():
        if metadata.get(key) != expected_value:
            raise ValueError(f"Invalid embedding metadata: {key}")

    books = payload.get("books")

    if not isinstance(books, list) or len(books) != EXPECTED_BOOK_COUNT:
        raise ValueError("Expected exactly 100 books.")

    isbn_values = []

    for book in books:
        if not isinstance(book, dict):
            raise ValueError("Invalid book document.")

        isbn = book.get("isbn")
        if not isinstance(isbn, str) or not isbn.strip():
            raise ValueError("Invalid ISBN.")
        isbn_values.append(isbn)

        if not isinstance(book.get("author"), str):
            raise ValueError(f"Invalid author for ISBN {isbn}.")

        if not isinstance(book.get("categories"), list):
            raise ValueError(f"Invalid categories for ISBN {isbn}.")

        if not isinstance(book.get("themes"), list):
            raise ValueError(f"Invalid themes for ISBN {isbn}.")

        embedding_text = book.get("embedding_text")
        if (
            not isinstance(embedding_text, str)
            or not embedding_text.startswith("passage: ")
        ):
            raise ValueError(f"Invalid embedding text for ISBN {isbn}.")

        vector = book.get("embedding")

        if not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSIONS:
            raise ValueError(f"Invalid embedding dimensions for ISBN {isbn}.")

        if not all(
            type(value) in (float, int) and math.isfinite(value)
            for value in vector
        ):
            raise ValueError(f"Invalid embedding values for ISBN {isbn}.")

        norm = math.sqrt(sum(value * value for value in vector))
        if abs(norm - 1.0) >= 1e-5:
            raise ValueError(f"Embedding is not normalized for ISBN {isbn}.")

    if len(set(isbn_values)) != EXPECTED_BOOK_COUNT:
        raise ValueError("Duplicate ISBN values detected.")

    print("Source SHA-256: VERIFIED")
    print("Validated books:", len(books))
    print("Unique ISBN:", len(set(isbn_values)))
    print("Embedding dimensions:", EMBEDDING_DIMENSIONS)

    return books


def prepare_documents(books):
    """Reuse the document schema from notebook 06."""
    documents = []

    for book in books:
        document = {key: value for key, value in book.items() if key != "isbn"}
        document["_id"] = book["isbn"]
        document["isbn"] = book["isbn"]
        document["embedding_model"] = MODEL_NAME
        documents.append(document)

    return documents


def import_books(documents):
    """Upsert only the approved sample into its dedicated collection."""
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

        database = client[DATABASE_NAME]
        database.command("ping")

        collection = database[COLLECTION_NAME]
        expected_ids = {document["_id"] for document in documents}

        # Abort if the collection contains any unexpected document.
        existing_ids = set(collection.distinct("_id"))
        unexpected_ids = existing_ids - expected_ids

        if unexpected_ids:
            raise RuntimeError(
                "Import aborted: target collection contains unexpected ISBNs."
            )

        print("MongoDB connection: SUCCESS")
        print("Target:", f"{DATABASE_NAME}.{COLLECTION_NAME}")
        print("Existing documents:", len(existing_ids))

        operations = [
            ReplaceOne({"_id": document["_id"]}, document, upsert=True)
            for document in documents
        ]

        # This is the only database write in this script.
        result = collection.bulk_write(operations, ordered=True)

        if not result.acknowledged:
            raise RuntimeError("MongoDB did not acknowledge the import.")

        final_count = collection.count_documents({})
        final_ids = set(collection.distinct("_id"))

        print("Upserted:", result.upserted_count)
        print("Matched:", result.matched_count)
        print("Modified:", result.modified_count)
        print("Final document count:", final_count)

        if final_count != EXPECTED_BOOK_COUNT or final_ids != expected_ids:
            raise RuntimeError("Post-import integrity verification failed.")

        print("IMPORT VALIDATION: PASSED")

    finally:
        client.close()


def main():
    books = load_and_validate_books()
    documents = prepare_documents(books)

    if len(documents) != EXPECTED_BOOK_COUNT:
        raise RuntimeError("Unexpected number of prepared documents.")

    print("Document preparation: PASSED")
    import_books(documents)


if __name__ == "__main__":
    main()
