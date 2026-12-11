"""Bottle web application: HTML pages plus a small JSON API."""

from __future__ import annotations

import hmac
import secrets
from pathlib import Path

import bottle

from search_engine.config import DEFAULT_ALLOWED_HOSTS
from search_engine.snippets import make_snippet
from search_engine.store import MAX_QUERY_LENGTH, DocumentStore, ValidationError, validate_query

PACKAGE_DIR = Path(__file__).resolve().parent
TEMPLATE_LOOKUP = [str(PACKAGE_DIR / "views")]
STATIC_DIR = PACKAGE_DIR / "static"
CSRF_COOKIE = "csrf_token"
DEFAULT_LIMIT = 10
MAX_LIMIT = 50

# Bottle's 100 KB default rejects bodies inside the 20,000-character limit once
# non-ASCII text is URL- or JSON-escaped (up to 12 bytes per character).
bottle.BaseRequest.MEMFILE_MAX = 1024 * 1024

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; img-src 'self'; form-action 'self'; "
    "frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def render(name: str, **context: object) -> str:
    return bottle.template(name, template_lookup=TEMPLATE_LOOKUP, **context)


def _parse_limit(raw: str | None) -> int:
    try:
        value = int(raw) if raw else DEFAULT_LIMIT
    except ValueError as exc:
        raise ValidationError("limit must be an integer") from exc
    return max(1, min(value, MAX_LIMIT))


def _host_name(host_header: str) -> str:
    host = host_header.strip().lower()
    if host.startswith("["):
        return host.partition("]")[0] + "]"
    return host.rpartition(":")[0] if ":" in host else host


def create_app(
    store: DocumentStore,
    *,
    api_token: str | None = None,
    secure_cookies: bool = False,
    allowed_hosts: tuple[str, ...] = DEFAULT_ALLOWED_HOSTS,
) -> bottle.Bottle:
    """Build the WSGI application around ``store``.

    ``api_token``, when set, is required as a ``Bearer`` token to add
    documents through the JSON API. Without it the API is read-only.
    Requests whose ``Host`` is not in ``allowed_hosts`` get 400, which blocks
    DNS-rebinding attacks; ``"*"`` allows any host.
    """
    app = bottle.Bottle()
    app.config["search_engine.store"] = store
    allowed = {h.lower() for h in allowed_hosts}

    @app.hook("before_request")
    def check_host() -> None:
        if "*" not in allowed and _host_name(bottle.request.get_header("Host", "")) not in allowed:
            bottle.abort(400, "Host not allowed. Add it to SEARCH_ENGINE_ALLOWED_HOSTS.")

    @app.hook("after_request")
    def add_security_headers() -> None:
        for name, value in SECURITY_HEADERS.items():
            bottle.response.set_header(name, value)

    def issue_csrf_token() -> str:
        token = secrets.token_urlsafe(32)
        bottle.response.set_cookie(
            CSRF_COOKIE, token, httponly=True, samesite="strict", secure=secure_cookies, path="/"
        )
        return token

    def check_csrf_token() -> None:
        cookie = bottle.request.get_cookie(CSRF_COOKIE) or ""
        submitted = bottle.request.forms.getunicode("csrf_token") or ""
        if not cookie or not hmac.compare_digest(cookie, submitted):
            bottle.abort(403, "Invalid or missing CSRF token. Reload the form and try again.")

    def run_search() -> tuple[str, list[dict[str, object]], int]:
        query = validate_query(bottle.request.query.getunicode("q") or "")
        limit = _parse_limit(bottle.request.query.get("limit"))
        results = store.search(query, limit=limit) if query else []
        return query, [{"result": r, "snippet": make_snippet(r.document.body, query)} for r in results], limit

    @app.get("/")
    def home() -> str:
        return render("home", query="", document_count=store.count(), max_query_length=MAX_QUERY_LENGTH)

    @app.get("/search")
    def search() -> str:
        try:
            query, results, _ = run_search()
        except ValidationError as exc:
            bottle.response.status = 400
            return render("results", query="", results=[], error=str(exc), max_query_length=MAX_QUERY_LENGTH)
        if not query:
            bottle.redirect("/", 303)
        return render("results", query=query, results=results, error=None, max_query_length=MAX_QUERY_LENGTH)

    @app.get("/documents/new")
    def new_document() -> str:
        return render("new_document", csrf_token=issue_csrf_token(), form={}, error=None, query="")

    @app.post("/documents")
    def create_document() -> str:
        check_csrf_token()
        form = {key: bottle.request.forms.getunicode(key) or "" for key in ("title", "body", "url")}
        try:
            document = store.add(form["title"], form["body"], form["url"])
        except ValidationError as exc:
            bottle.response.status = 400
            return render("new_document", csrf_token=issue_csrf_token(), form=form, error=str(exc), query="")
        bottle.response.status = 201
        return render("document_added", document=document, query="")

    @app.get("/static/<filename:path>")
    def static(filename: str) -> bottle.HTTPResponse:
        return bottle.static_file(filename, root=str(STATIC_DIR))

    @app.get("/healthz")
    def healthz() -> dict[str, object]:
        return {"status": "ok", "documents": store.count()}

    @app.get("/api/search")
    def api_search() -> dict[str, object]:
        try:
            query, results, limit = run_search()
        except ValidationError as exc:
            bottle.abort(400, str(exc))
        return {
            "query": query,
            "limit": limit,
            "results": [{**r["result"].document.to_dict(), "score": r["result"].score} for r in results],
        }

    @app.post("/api/documents")
    def api_create_document() -> dict[str, object]:
        if not api_token:
            bottle.abort(403, "The JSON API is read-only. Set SEARCH_ENGINE_API_TOKEN to enable writes.")
        supplied = bottle.request.get_header("Authorization", "")
        if not hmac.compare_digest(supplied.encode(), f"Bearer {api_token}".encode()):
            bottle.abort(401, "Missing or invalid bearer token.")
        payload = bottle.request.json
        if not isinstance(payload, dict):
            bottle.abort(400, "Request body must be a JSON object with title and body.")
        try:
            document = store.add(payload.get("title", ""), payload.get("body", ""), payload.get("url", ""))
        except ValidationError as exc:
            bottle.abort(400, str(exc))
        bottle.response.status = 201
        return document.to_dict()

    def error_page(error: bottle.HTTPError) -> str:
        if bottle.request.path.startswith("/api/") or bottle.request.path == "/healthz":
            bottle.response.content_type = "application/json"
            return bottle.json_dumps({"error": error.body, "status": error.status_code})
        return render("error", status=error.status_line, message=error.body, query="")

    for code in (400, 401, 403, 404, 405, 413):
        app.error(code)(error_page)

    @app.error(500)
    def server_error(error: bottle.HTTPError) -> str:
        error.body = "Something went wrong on our side."
        return error_page(error)

    return app
