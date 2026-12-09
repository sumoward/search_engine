"""A small full-text search engine demo built on Bottle and MongoDB."""

from search_engine.app import create_app
from search_engine.store import Document, MemoryStore, SearchResult

__all__ = ["Document", "MemoryStore", "SearchResult", "create_app"]
__version__ = "2.0.0"
