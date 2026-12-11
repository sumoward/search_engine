"""Document storage and ranking backends.

Two interchangeable backends implement :class:`DocumentStore`:

* :class:`MemoryStore` keeps an inverted index in memory and ranks with TF-IDF.
  It needs no services, so it is the default for local development and tests.
* :class:`MongoStore` persists documents in MongoDB and ranks with a MongoDB
  text index.
"""

from __future__ import annotations

import math
import re
import threading
import uuid
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol
from urllib.parse import urlparse

if TYPE_CHECKING:
    from pymongo.collection import Collection

MAX_TITLE_LENGTH = 200
MAX_BODY_LENGTH = 20_000
MAX_URL_LENGTH = 2_000
MAX_QUERY_LENGTH = 200
TITLE_WEIGHT = 3

TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "was",
        "were",
        "with",
    }
)


class ValidationError(ValueError):
    """Raised when a document or query fails validation."""


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    body: str
    url: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"id": self.id, "title": self.title, "body": self.body, "url": self.url}


@dataclass(frozen=True)
class SearchResult:
    document: Document
    score: float


class DocumentStore(Protocol):
    def add(self, title: str, body: str, url: str = "") -> Document: ...

    def search(self, query: str, limit: int = 10) -> list[SearchResult]: ...

    def count(self) -> int: ...


def normalize(word: str) -> str:
    """Lowercase ``word`` and fold simple English plurals onto a shared stem.

    A trailing ``e`` is dropped after plural folding so both spellings meet:
    ``size``/``sizes`` -> ``siz``, ``cache``/``caches`` -> ``cach``.
    """
    word = word.casefold()
    if len(word) > 4 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif word.endswith(("xes", "ches", "shes", "sses", "zes")):
        word = word[:-2]
    elif len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    if len(word) > 3 and word.endswith("e"):
        word = word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    """Split text into normalized word tokens, dropping common stop words."""
    return [normalize(t) for t in TOKEN_RE.findall(text) if t.casefold() not in STOP_WORDS]


def validate_document(title: str, body: str, url: str = "") -> tuple[str, str, str]:
    """Return a cleaned ``(title, body, url)`` tuple or raise :class:`ValidationError`."""
    if not all(isinstance(v, str) for v in (title, body, url)):
        raise ValidationError("title, body and url must be strings")
    title, url = title.strip(), url.strip()
    body = body.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not title:
        raise ValidationError("title is required")
    if len(title) > MAX_TITLE_LENGTH:
        raise ValidationError(f"title must be at most {MAX_TITLE_LENGTH} characters")
    if not body:
        raise ValidationError("body is required")
    if len(body) > MAX_BODY_LENGTH:
        raise ValidationError(f"body must be at most {MAX_BODY_LENGTH} characters")
    if url:
        if len(url) > MAX_URL_LENGTH:
            raise ValidationError(f"url must be at most {MAX_URL_LENGTH} characters")
        try:
            parsed = urlparse(url)
            valid = parsed.scheme in ("http", "https") and bool(parsed.hostname)
            parsed.port  # noqa: B018 - raises ValueError for a non-numeric or out-of-range port
        except ValueError:
            valid = False
        if not valid:
            raise ValidationError("url must be an absolute http(s) URL")
    return title, body, url


def validate_query(query: str) -> str:
    """Return a cleaned query string or raise :class:`ValidationError`."""
    if not isinstance(query, str):
        raise ValidationError("query must be a string")
    query = query.strip()
    if len(query) > MAX_QUERY_LENGTH:
        raise ValidationError(f"query must be at most {MAX_QUERY_LENGTH} characters")
    return query


class MemoryStore:
    """Thread-safe in-memory inverted index ranked with TF-IDF."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._documents: dict[str, Document] = {}
        self._term_freqs: dict[str, Counter[str]] = {}
        self._postings: dict[str, set[str]] = {}

    def add(self, title: str, body: str, url: str = "") -> Document:
        title, body, url = validate_document(title, body, url)
        doc = Document(id=uuid.uuid4().hex, title=title, body=body, url=url)
        freqs: Counter[str] = Counter(tokenize(body))
        for token in tokenize(title):
            freqs[token] += TITLE_WEIGHT
        with self._lock:
            self._documents[doc.id] = doc
            self._term_freqs[doc.id] = freqs
            for token in freqs:
                self._postings.setdefault(token, set()).add(doc.id)
        return doc

    def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        terms = set(tokenize(validate_query(query)))
        if not terms or limit <= 0:
            return []
        with self._lock:
            total = len(self._documents)
            scores: Counter[str] = Counter()
            for term in terms:
                postings = self._postings.get(term, set())
                if not postings:
                    continue
                idf = math.log(1 + total / len(postings))
                for doc_id in postings:
                    freqs = self._term_freqs[doc_id]
                    length = sum(freqs.values())
                    scores[doc_id] += (freqs[term] / length) * idf
            ranked = sorted(scores.items(), key=lambda item: (-item[1], self._documents[item[0]].title))
            return [SearchResult(self._documents[d], round(s, 6)) for d, s in ranked[:limit]]

    def count(self) -> int:
        with self._lock:
            return len(self._documents)


class MongoStore:
    """MongoDB-backed store ranked with a weighted text index."""

    INDEX_NAME = "title_body_text"

    def __init__(self, collection: Collection) -> None:
        self._collection = collection
        self._collection.create_index(
            [("title", "text"), ("body", "text")],
            name=self.INDEX_NAME,
            weights={"title": TITLE_WEIGHT, "body": 1},
            default_language="english",
        )

    @classmethod
    def from_uri(cls, uri: str, database: str, collection: str = "documents") -> MongoStore:
        from pymongo import MongoClient

        client: MongoClient = MongoClient(uri, serverSelectionTimeoutMS=5_000, tz_aware=True)
        return cls(client[database][collection])

    def add(self, title: str, body: str, url: str = "") -> Document:
        title, body, url = validate_document(title, body, url)
        result = self._collection.insert_one({"title": title, "body": body, "url": url})
        return Document(id=str(result.inserted_id), title=title, body=body, url=url)

    def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        query = validate_query(query)
        if not tokenize(query) or limit <= 0:
            return []
        score = {"$meta": "textScore"}
        cursor = (
            self._collection.find(
                {"$text": {"$search": query}},
                {"title": 1, "body": 1, "url": 1, "score": score},
            )
            .sort([("score", score)])
            .limit(limit)
        )
        return [
            SearchResult(
                Document(id=str(d["_id"]), title=d["title"], body=d["body"], url=d.get("url", "")),
                round(float(d["score"]), 6),
            )
            for d in cursor
        ]

    def count(self) -> int:
        return self._collection.estimated_document_count()
