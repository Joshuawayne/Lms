"""Browsers must be able to preflight every HTTP method the API's routes use."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.bootstrap import create_app
from app.config import Settings

ORIGIN = "http://localhost:3000"


def _client() -> TestClient:
    return TestClient(
        create_app(Settings(_env_file=None, environment="test", cors_origins=[ORIGIN]))
    )


def test_every_route_method_passes_cors_preflight() -> None:
    with _client() as client:
        # The OpenAPI document lists every published path and method, however routers are nested.
        paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
        methods_by_path: dict[str, set[str]] = {
            path: {m.upper() for m in operations if m != "parameters"}
            for path, operations in paths.items()
            if path.startswith("/api/v1")
        }
        assert any("PUT" in m for m in methods_by_path.values())
        for path, methods in methods_by_path.items():
            for method in methods:
                res = client.options(
                    path.replace("{", "").replace("}", ""),
                    headers={
                        "Origin": ORIGIN,
                        "Access-Control-Request-Method": method,
                        "Access-Control-Request-Headers": "content-type,x-csrf-token",
                    },
                )
                assert res.status_code == 200, f"{method} {path} preflight failed: {res.text}"
                assert method in res.headers["access-control-allow-methods"]
