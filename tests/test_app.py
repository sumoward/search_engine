from __future__ import annotations

import re

import pytest
from webtest import TestApp

from search_engine.app import create_app
from search_engine.store import MemoryStore
from tests.conftest import API_TOKEN


def csrf_from(page) -> str:
    return re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)


def test_home_page_shows_search_form_and_count(client: TestApp) -> None:
    page = client.get("/")
    assert "12 documents indexed" in page.text
    assert page.forms[0].action == "/search"


def test_search_page_lists_ranked_results_with_highlights(client: TestApp) -> None:
    page = client.get("/search", {"q": "mongodb text index"})
    assert "MongoDB text indexes" in page.text
    assert "<mark>" in page.text


def test_search_with_no_results(client: TestApp) -> None:
    page = client.get("/search", {"q": "nonexistentterm"})
    assert "No documents match" in page.text


def test_empty_search_redirects_home(client: TestApp) -> None:
    assert client.get("/search", {"q": "  "}).status_int == 303


def test_overlong_query_is_rejected(client: TestApp) -> None:
    page = client.get("/search", {"q": "a" * 201}, status=400)
    assert "at most 200 characters" in page.text


def test_user_input_is_html_escaped(client: TestApp, store: MemoryStore) -> None:
    store.add("<script>alert(1)</script>", "payload <img src=x onerror=alert(1)>")
    page = client.get("/search", {"q": "<script>alert payload"})
    assert "<script>alert(1)</script>" not in page.text
    assert "&lt;script&gt;" in page.text
    assert "<img src=x" not in page.text


def test_security_headers_present(client: TestApp) -> None:
    response = client.get("/")
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_add_document_through_form(client: TestApp) -> None:
    form = client.get("/documents/new").forms["document-form"]
    form["title"] = "Quokka facts"
    form["body"] = "The quokka is a small marsupial."
    response = form.submit(status=201)
    assert "Quokka facts" in response.text
    assert "Quokka facts" in client.get("/search", {"q": "quokka"}).text


def test_add_document_form_reports_validation_errors(client: TestApp) -> None:
    form = client.get("/documents/new").forms["document-form"]
    form["title"] = "Bad url"
    form["body"] = "body"
    form["url"] = "ftp://example.com"
    response = form.submit(status=400)
    assert "absolute http(s) URL" in response.text
    assert 'value="Bad url"' in response.text


def test_add_document_rejects_missing_or_wrong_csrf_token(client: TestApp) -> None:
    client.post("/documents", {"title": "t", "body": "b"}, status=403)
    page = client.get("/documents/new")
    client.post("/documents", {"title": "t", "body": "b", "csrf_token": csrf_from(page) + "x"}, status=403)
    client.post("/documents", {"title": "t", "body": "b", "csrf_token": csrf_from(page)}, status=201)


def test_csrf_cookie_is_http_only_and_same_site(client: TestApp) -> None:
    cookie = client.get("/documents/new").headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "samesite=strict" in cookie.lower()


def test_api_search_returns_json(client: TestApp) -> None:
    data = client.get("/api/search", {"q": "python", "limit": "3"}).json
    assert data["query"] == "python"
    assert data["limit"] == 3
    assert len(data["results"]) == 3
    assert {"id", "title", "body", "url", "score"} <= data["results"][0].keys()


def test_api_search_validates_limit(client: TestApp) -> None:
    assert client.get("/api/search", {"q": "python", "limit": "999"}).json["limit"] == 50
    assert client.get("/api/search", {"q": "python", "limit": "abc"}, status=400).json["status"] == 400


def test_api_create_document_requires_token(client: TestApp) -> None:
    payload = {"title": "API doc", "body": "Created through the API."}
    client.post_json("/api/documents", payload, status=401)
    client.post_json("/api/documents", payload, headers={"Authorization": "Bearer wrong"}, status=401)
    created = client.post_json(
        "/api/documents", payload, headers={"Authorization": f"Bearer {API_TOKEN}"}, status=201
    ).json
    assert created["title"] == "API doc"
    assert client.get("/api/search", {"q": "api"}).json["results"][0]["id"] == created["id"]


def test_api_create_document_validates_payload(client: TestApp) -> None:
    headers = {"Authorization": f"Bearer {API_TOKEN}"}
    assert "title is required" in client.post_json("/api/documents", {"body": "x"}, headers=headers, status=400).text
    client.post_json("/api/documents", ["not", "an", "object"], headers=headers, status=400)


def test_api_is_read_only_without_token(read_only_client: TestApp) -> None:
    read_only_client.post_json("/api/documents", {"title": "t", "body": "b"}, status=403)


def test_healthz(client: TestApp) -> None:
    assert client.get("/healthz").json == {"status": "ok", "documents": 12}


def test_not_found_pages(client: TestApp) -> None:
    assert "404" in client.get("/missing", status=404).text
    assert client.get("/api/missing", status=404).json["status"] == 404


def test_static_css_served(client: TestApp) -> None:
    assert client.get("/static/style.css").content_type == "text/css"
    client.get("/static/../app.py", status=[403, 404])


def test_large_multibyte_document_fits_request_limit(client) -> None:
    api_headers = {"Authorization": f"Bearer {API_TOKEN}"}
    body = "\u6587" * 20_000
    res = client.post_json("/api/documents", {"title": "CJK", "body": body}, headers=api_headers)
    assert res.status_int == 201
    form = client.get("/documents/new").forms["document-form"]
    form["title"] = "CJK form"
    form["body"] = body
    assert form.submit().status_int == 201


@pytest.mark.parametrize("host", ["localhost", "localhost:8080", "127.0.0.1:8080", "[::1]:8080"])
def test_allowed_hosts_are_served(client, host: str) -> None:
    assert client.get("/healthz", headers={"Host": host}).status_int == 200


def test_unknown_host_is_rejected(client) -> None:
    res = client.get("/api/search?q=mongo", headers={"Host": "evil.example:8080"}, status=400)
    assert res.headers["X-Content-Type-Options"] == "nosniff"


def test_wildcard_allows_any_host(store) -> None:
    app = TestApp(create_app(store, allowed_hosts=("*",)))
    assert app.get("/healthz", headers={"Host": "search.example.com"}).status_int == 200
