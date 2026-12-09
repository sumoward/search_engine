"""Integration tests against a real MongoDB, enabled by SEARCH_ENGINE_TEST_MONGO_URI."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import pytest

from search_engine.store import MongoStore, ValidationError

MONGO_URI = os.environ.get("SEARCH_ENGINE_TEST_MONGO_URI")
pytestmark = pytest.mark.skipif(not MONGO_URI, reason="SEARCH_ENGINE_TEST_MONGO_URI not set")


@pytest.fixture
def mongo_store() -> Iterator[MongoStore]:
    database = f"search_engine_test_{uuid.uuid4().hex[:8]}"
    store = MongoStore.from_uri(MONGO_URI, database)
    yield store
    store._collection.database.client.drop_database(database)


def test_mongo_store_add_and_search(mongo_store: MongoStore) -> None:
    mongo_store.add("Gardening", "Notes about bottle gourds and other plants.")
    bottle_doc = mongo_store.add("Bottle", "A Python web framework.", "https://bottlepy.org")
    results = mongo_store.search("bottle")
    assert [r.document.title for r in results] == ["Bottle", "Gardening"]
    assert results[0].document == bottle_doc
    assert mongo_store.count() == 2
    assert mongo_store.search("the") == []


def test_mongo_store_validates(mongo_store: MongoStore) -> None:
    with pytest.raises(ValidationError):
        mongo_store.add("", "body")
