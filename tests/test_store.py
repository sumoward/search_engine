from __future__ import annotations

import itertools
import re

import pytest

from search_engine.config import Settings
from search_engine.snippets import make_snippet
from search_engine.store import MAX_QUERY_LENGTH, MemoryStore, ValidationError, tokenize


def test_tokenize_examples() -> None:
    assert tokenize("The Quick brown FOX") == ["quick", "brown", "fox"]
    assert tokenize("café-au-lait") == ["café", "au", "lait"]
    assert tokenize("the a of") == []


@pytest.mark.parametrize(
    ("singular", "plural"),
    [
        ("index", "indexes"),
        ("query", "queries"),
        ("engine", "engines"),
        ("box", "boxes"),
        ("size", "sizes"),
        ("buzz", "buzzes"),
        ("match", "matches"),
        ("horse", "horses"),
        ("class", "classes"),
    ],
)
def test_plurals_and_singulars_share_a_token(singular: str, plural: str) -> None:
    assert tokenize(singular) == tokenize(plural)


def test_unrelated_words_stay_distinct() -> None:
    assert tokenize("sit") != tokenize("site")
    assert MemoryStore().search("sit") == []


def test_tokenize_keeps_words_ending_in_s() -> None:
    assert tokenize("class status analysis") == ["class", "status", "analysis"]


def test_plural_query_matches_singular_document() -> None:
    store = MemoryStore()
    doc = store.add("Index", "A single index.")
    assert store.search("indexes")[0].document == doc


def test_search_ranks_most_relevant_first(store: MemoryStore) -> None:
    results = store.search("inverted index")
    assert results[0].document.title == "Inverted index"
    assert all(a.score >= b.score for a, b in itertools.pairwise(results))


def test_title_matches_outrank_body_matches() -> None:
    store = MemoryStore()
    store.add("Gardening", "Notes about bottle gourds and other plants.")
    store.add("Bottle", "A Python web framework.")
    assert [r.document.title for r in store.search("bottle")] == ["Bottle", "Gardening"]


def test_search_respects_limit_and_handles_no_match(store: MemoryStore) -> None:
    assert len(store.search("python", limit=2)) == 2
    assert store.search("zzzznotaword") == []
    assert store.search("the") == []
    assert store.search("python", limit=0) == []


def test_add_returns_document_and_updates_count() -> None:
    store = MemoryStore()
    doc = store.add("  Title  ", " Body text ", "https://example.com/page")
    assert (doc.title, doc.body, doc.url) == ("Title", "Body text", "https://example.com/page")
    assert store.count() == 1
    assert store.search("body")[0].document == doc


@pytest.mark.parametrize(
    ("title", "body", "url", "message"),
    [
        ("", "body", "", "title is required"),
        ("t", "  ", "", "body is required"),
        ("x" * 201, "body", "", "title must be at most"),
        ("t", "body", "javascript:alert(1)", "absolute http(s) URL"),
        ("t", "body", "/relative", "absolute http(s) URL"),
        ("t", "body", "http://[::1", "absolute http(s) URL"),
        ("t", "body", "http://example.com:abc/", "absolute http(s) URL"),
        ("t", "body", "http://example.com:99999/", "absolute http(s) URL"),
        ("t", "body", "http://:80/", "absolute http(s) URL"),
    ],
)
def test_add_rejects_invalid_documents(title: str, body: str, url: str, message: str) -> None:
    with pytest.raises(ValidationError, match=re.escape(message)):
        MemoryStore().add(title, body, url)


def test_add_normalizes_browser_line_breaks() -> None:
    body = "line\r\n" * 4_000
    assert len(body) > 20_000
    doc = MemoryStore().add("Lines", body)
    assert doc.body == ("line\n" * 4_000).strip()


def test_search_rejects_overlong_query(store: MemoryStore) -> None:
    with pytest.raises(ValidationError):
        store.search("a" * (MAX_QUERY_LENGTH + 1))


def test_make_snippet_highlights_terms_and_trims() -> None:
    text = "intro " * 100 + "The Search engine ranks results." + " outro" * 100
    segments = make_snippet(text, "search", width=80)
    assert ("Search", True) in segments
    assert segments[0] == ("…", False)
    assert segments[-1] == ("…", False)
    assert sum(len(s) for s, _ in segments) <= 82


def test_make_snippet_highlights_plural_forms() -> None:
    assert ("indexes", True) in make_snippet("Text indexes rank documents.", "index")


def test_make_snippet_without_terms_returns_plain_text() -> None:
    assert make_snippet("Short body", "the") == [("Short body", False)]


def test_settings_from_env() -> None:
    settings = Settings.from_env(
        {
            "SEARCH_ENGINE_PORT": "9000",
            "SEARCH_ENGINE_MONGO_URI": "mongodb://db",
            "SEARCH_ENGINE_SECURE_COOKIES": "true",
            "SEARCH_ENGINE_API_TOKEN": "",
        }
    )
    assert settings.port == 9000
    assert settings.mongo_uri == "mongodb://db"
    assert settings.secure_cookies is True
    assert settings.api_token is None
    assert settings.allowed_hosts == ("localhost", "127.0.0.1", "[::1]")
    custom = Settings.from_env({"SEARCH_ENGINE_ALLOWED_HOSTS": " Search.Example.com , localhost "})
    assert custom.allowed_hosts == ("search.example.com", "localhost")
    assert settings.host == "127.0.0.1"
    assert settings.debug is False
