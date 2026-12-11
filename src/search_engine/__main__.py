"""Command-line entry point: ``python -m search_engine [serve|seed]``."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from importlib import resources

import bottle

from search_engine.app import create_app
from search_engine.config import Settings
from search_engine.store import DocumentStore, MemoryStore, MongoStore

log = logging.getLogger("search_engine")


def build_store(settings: Settings) -> DocumentStore:
    if settings.mongo_uri:
        log.info("Using MongoDB database %r", settings.mongo_database)
        return MongoStore.from_uri(settings.mongo_uri, settings.mongo_database)
    log.info("SEARCH_ENGINE_MONGO_URI not set; using the in-memory store")
    return MemoryStore()


def load_sample_documents(store: DocumentStore) -> int:
    raw = resources.files("search_engine").joinpath("data/sample_documents.json").read_text(encoding="utf-8")
    documents = json.loads(raw)
    for doc in documents:
        store.add(doc["title"], doc["body"], doc.get("url", ""))
    return len(documents)


def seed_if_empty(store: DocumentStore) -> None:
    if store.count():
        log.info("Store already has %d documents; skipping sample data", store.count())
    else:
        log.info("Loaded %d sample documents", load_sample_documents(store))


def main(argv: Sequence[str] | None = None) -> int:
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(prog="search-engine", description=__doc__)
    sub = parser.add_subparsers(dest="command")
    serve = sub.add_parser("serve", help="run the web server (default)")
    serve.add_argument("--host", default=settings.host)
    serve.add_argument("--port", type=int, default=settings.port)
    serve.add_argument("--seed", action="store_true", help="load the sample documents first if the store is empty")
    sub.add_parser("seed", help="load the sample documents into an empty store and exit")
    args = parser.parse_args(argv)
    command = args.command or "serve"

    logging.basicConfig(level=logging.DEBUG if settings.debug else logging.INFO, format="%(levelname)s %(message)s")
    store = build_store(settings)

    if command == "seed" or getattr(args, "seed", False) or isinstance(store, MemoryStore):
        seed_if_empty(store)
    if command == "seed":
        return 0

    app = create_app(
        store,
        api_token=settings.api_token,
        secure_cookies=settings.secure_cookies,
        allowed_hosts=settings.allowed_hosts,
    )
    bottle.debug(settings.debug)
    bottle.run(
        app,
        server="waitress",
        host=getattr(args, "host", settings.host),
        port=getattr(args, "port", settings.port),
        quiet=not settings.debug,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
