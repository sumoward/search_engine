"""WSGI entry point for production servers, e.g. ``waitress-serve --call search_engine.wsgi:application``."""

from __future__ import annotations

import bottle

from search_engine.__main__ import build_store, load_sample_documents
from search_engine.app import create_app
from search_engine.config import Settings
from search_engine.store import MemoryStore


def application() -> bottle.Bottle:
    settings = Settings.from_env()
    store = build_store(settings)
    if isinstance(store, MemoryStore):
        load_sample_documents(store)
    return create_app(
        store,
        api_token=settings.api_token,
        secure_cookies=settings.secure_cookies,
        allowed_hosts=settings.allowed_hosts,
    )
