"""Runtime settings, read from ``SEARCH_ENGINE_*`` environment variables."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

_TRUE = {"1", "true", "yes", "on"}
DEFAULT_ALLOWED_HOSTS = ("localhost", "127.0.0.1", "[::1]")


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8080
    mongo_uri: str | None = None
    mongo_database: str = "search_engine"
    api_token: str | None = None
    secure_cookies: bool = False
    debug: bool = False
    allowed_hosts: tuple[str, ...] = DEFAULT_ALLOWED_HOSTS

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env

        def flag(name: str) -> bool:
            return env.get(name, "").strip().lower() in _TRUE

        return cls(
            host=env.get("SEARCH_ENGINE_HOST", cls.host),
            port=int(env.get("SEARCH_ENGINE_PORT", cls.port)),
            mongo_uri=env.get("SEARCH_ENGINE_MONGO_URI") or None,
            mongo_database=env.get("SEARCH_ENGINE_MONGO_DATABASE", cls.mongo_database),
            api_token=env.get("SEARCH_ENGINE_API_TOKEN") or None,
            secure_cookies=flag("SEARCH_ENGINE_SECURE_COOKIES"),
            debug=flag("SEARCH_ENGINE_DEBUG"),
            allowed_hosts=tuple(
                h.strip().lower() for h in env.get("SEARCH_ENGINE_ALLOWED_HOSTS", "").split(",") if h.strip()
            )
            or DEFAULT_ALLOWED_HOSTS,
        )
