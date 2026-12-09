from __future__ import annotations

import pytest
from webtest import TestApp

from search_engine import __main__ as cli
from search_engine import wsgi
from search_engine.config import Settings
from search_engine.store import MemoryStore


def test_build_store_defaults_to_memory() -> None:
    assert isinstance(cli.build_store(Settings()), MemoryStore)


def test_seed_command_loads_sample_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    store = MemoryStore()
    monkeypatch.setattr(cli, "build_store", lambda settings: store)
    assert cli.main(["seed"]) == 0
    assert store.count() == 12
    assert cli.main(["seed"]) == 0
    assert store.count() == 12, "seeding is idempotent"


def test_serve_seeds_memory_store_and_runs_waitress(monkeypatch: pytest.MonkeyPatch) -> None:
    store = MemoryStore()
    calls: dict[str, object] = {}
    monkeypatch.setattr(cli, "build_store", lambda settings: store)
    monkeypatch.setattr(cli.bottle, "run", lambda app, **kwargs: calls.update(kwargs))
    assert cli.main(["serve", "--host", "0.0.0.0", "--port", "9001"]) == 0  # noqa: S104
    assert store.count() == 12
    assert calls["server"] == "waitress"
    assert (calls["host"], calls["port"]) == ("0.0.0.0", 9001)  # noqa: S104


def test_wsgi_application_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEARCH_ENGINE_MONGO_URI", raising=False)
    client = TestApp(wsgi.application())
    assert client.get("/healthz").json["documents"] == 12
