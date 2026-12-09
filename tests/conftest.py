from __future__ import annotations

import pytest
from webtest import TestApp

from search_engine.__main__ import load_sample_documents
from search_engine.app import create_app
from search_engine.store import MemoryStore

API_TOKEN = "test-token"


@pytest.fixture
def store() -> MemoryStore:
    store = MemoryStore()
    load_sample_documents(store)
    return store


@pytest.fixture
def client(store: MemoryStore) -> TestApp:
    return TestApp(create_app(store, api_token=API_TOKEN))


@pytest.fixture
def read_only_client(store: MemoryStore) -> TestApp:
    return TestApp(create_app(store))
