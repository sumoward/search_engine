# Search Engine

A small, complete full-text search engine built with [Bottle](https://bottlepy.org) and
[MongoDB](https://www.mongodb.com). Add documents through a web form or a JSON API, then search
them with ranked, highlighted results.

It started in 2013 as a "first steps" demo of Bottle with Mongo and has been rebuilt as a tidy
example of a small Python web service: typed code, tests, CI, Docker and secure defaults.

## Features

- **Ranked search.** Two interchangeable backends behind one interface:
  - `MemoryStore`: an in-memory inverted index with TF-IDF scoring. No services needed.
  - `MongoStore`: MongoDB with a weighted text index (`$text` + `textScore`).
- **Title boost, stop words and plural folding** (`indexes` matches `index`).
- **Highlighted snippets** centred on the first match.
- **HTML pages** for search and adding documents, and a **JSON API**.
- **12 sample documents** so the demo is useful immediately.
- **Secure by default:** output escaping, CSRF tokens on forms, strict Content Security Policy and
  other security headers, input length limits, `http(s)`-only links, token-protected API writes,
  binds to `127.0.0.1` with debug off, runs as a non-root user in Docker.

## Quick start

Requires Python 3.10+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
search-engine serve           # http://127.0.0.1:8080, in-memory store with sample data
```

### With MongoDB (Docker Compose)

```bash
docker compose up --build     # http://127.0.0.1:8080, data persisted in the mongo-data volume
```

Or point at any MongoDB:

```bash
export SEARCH_ENGINE_MONGO_URI=mongodb://localhost:27017
search-engine seed            # load the sample documents (skipped if any exist)
search-engine serve
```

## Configuration

All settings are environment variables; see [`.env.example`](.env.example). The app does not
load a `.env` file itself, so export it first (`set -a; . ./.env; set +a`).

| Variable | Default | Purpose |
| --- | --- | --- |
| `SEARCH_ENGINE_HOST` | `127.0.0.1` | Interface to bind. Use `0.0.0.0` in containers. |
| `SEARCH_ENGINE_PORT` | `8080` | Port to listen on. |
| `SEARCH_ENGINE_MONGO_URI` | unset | MongoDB URI. Unset uses the in-memory store. |
| `SEARCH_ENGINE_MONGO_DATABASE` | `search_engine` | Database name. |
| `SEARCH_ENGINE_API_TOKEN` | unset | Enables `POST /api/documents` with this bearer token. |
| `SEARCH_ENGINE_SECURE_COOKIES` | `0` | Set to `1` when served over HTTPS. |
| `SEARCH_ENGINE_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Comma-separated `Host` names to serve; others get 400 (blocks DNS rebinding). Add your domain when deployed, or `*` to allow any. |
| `SEARCH_ENGINE_DEBUG` | `0` | Bottle debug mode and verbose logs. Never enable in production. |

## HTTP endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Home page with the search box. |
| `GET` | `/search?q=…&limit=…` | Ranked results page (`limit` 1–50, default 10). |
| `GET` | `/documents/new` | Form to add a document. |
| `POST` | `/documents` | Add a document from the form (CSRF protected). |
| `GET` | `/api/search?q=…&limit=…` | Search results as JSON. |
| `POST` | `/api/documents` | Add a document as JSON. Requires `Authorization: Bearer $SEARCH_ENGINE_API_TOKEN`. |
| `GET` | `/healthz` | Health check with the document count. |

```bash
curl 'http://127.0.0.1:8080/api/search?q=mongodb+index&limit=2'

curl -X POST http://127.0.0.1:8080/api/documents \
  -H "Authorization: Bearer $SEARCH_ENGINE_API_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"title": "Hello", "body": "My first document", "url": "https://example.com"}'
```

## Project layout

```
src/search_engine/
  app.py          Bottle app factory: routes, CSRF, security headers, error pages
  store.py        Document model, validation, MemoryStore and MongoStore
  snippets.py     Highlighted result excerpts
  config.py       Settings from environment variables
  __main__.py     CLI: `search-engine serve | seed`
  wsgi.py         Factory for external WSGI servers
  views/          SimpleTemplate pages
  static/         Stylesheet
  data/           Sample documents
tests/            pytest + WebTest suite
```

## Development

```bash
pre-commit install            # ruff lint + format on commit
ruff check . && ruff format --check .
pytest --cov=search_engine
```

MongoDB integration tests run when `SEARCH_ENGINE_TEST_MONGO_URI` is set (CI sets it with a
MongoDB service container):

```bash
docker run -d --rm -p 27017:27017 mongo:7
SEARCH_ENGINE_TEST_MONGO_URI=mongodb://localhost:27017 pytest
```

For production, serve with any WSGI server, for example
`waitress-serve --call search_engine.wsgi:application`, behind HTTPS with
`SEARCH_ENGINE_SECURE_COOKIES=1` and your domain in `SEARCH_ENGINE_ALLOWED_HOSTS`.

## Documentation

- [Wiki seed pages](wiki/Home.md) in this repository (to be published to the GitHub wiki)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)

## Licence

MIT — see [LICENSE](LICENSE).
