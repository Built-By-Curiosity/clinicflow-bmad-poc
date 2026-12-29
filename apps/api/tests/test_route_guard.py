"""AD-7: every route except /health and /auth/login has a role check."""

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import iter_route_contexts

from clinicflow_api.auth.dependencies import RoleGuard, require_roles
from clinicflow_api.auth.models import Role
from clinicflow_api.main import create_app

PUBLIC = {("GET", "/health"), ("POST", "/auth/login")}


def _has_guard(dependant: Dependant | None) -> bool:
    return dependant is not None and any(
        isinstance(d.call, RoleGuard) or _has_guard(d) for d in dependant.dependencies
    )


def walk(app: FastAPI) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """(guarded, unguarded) routes as (method, path).

    `app.routes` keeps included routers nested, so looping over it would skip their routes;
    iter_route_contexts flattens them.
    """
    guarded: set[tuple[str, str]] = set()
    unguarded: set[tuple[str, str]] = set()
    for route in iter_route_contexts(app.routes):
        # Mounts and websockets have no methods; they still have to be guarded.
        found = {(method, route.path or "?") for method in route.methods or {"*"}}
        (guarded if _has_guard(getattr(route, "dependant", None)) else unguarded).update(found)
    return guarded, unguarded


def test_req_07_every_route_has_a_role_check() -> None:
    guarded, unguarded = walk(create_app())
    assert unguarded == PUBLIC
    assert ("GET", "/staff") in guarded  # proves the walk reaches included routers


def _endpoint() -> None: ...


def test_req_07_walk_catches_an_unguarded_route() -> None:
    app = create_app()
    inner = APIRouter()
    inner.add_api_route("/nested", _endpoint)
    inner.add_api_route("/ok", _endpoint, dependencies=[Depends(require_roles(Role.DOCTOR))])
    outer = APIRouter(prefix="/outer")
    outer.include_router(inner)
    app.include_router(outer)
    app.add_api_route("/direct", _endpoint, methods=["POST"])
    app.add_api_websocket_route("/ws", _endpoint)
    app.mount("/mounted", FastAPI())

    guarded, unguarded = walk(app)
    assert unguarded - PUBLIC == {
        ("GET", "/outer/nested"),
        ("POST", "/direct"),
        ("*", "/ws"),
        ("*", "/mounted"),
    }
    assert ("GET", "/outer/ok") in guarded


@pytest.mark.parametrize(("env", "status"), [("development", 200), ("production", 404)])
def test_api_docs_pages_exist_in_development_only(
    monkeypatch: pytest.MonkeyPatch, env: str, status: int
) -> None:
    from fastapi.testclient import TestClient

    from clinicflow_api.core.config import load_settings

    monkeypatch.setattr("clinicflow_api.main.get_settings", lambda: load_settings(APP_ENV=env))
    client = TestClient(create_app())
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == status, path
