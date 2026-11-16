#!/usr/bin/env python3
"""Write `packages/server/tests/fixtures/authz_snapshot.json` (authz-framework A0).

A golden record of who may call what **before** the permission catalogue
replaces the role ladder. It is generated once, on the branch point, and is
**never regenerated after task A1**: `test_authz_snapshot.py` (A3) proves the
new route table and key narrowing reproduce it exactly. Regenerating it would
turn that parity proof into a tautology.

Contents:

- `api`: every `STUDIO_AUTHZ_MATRIX` key -> the roles `role_at_least` allows.
- `v1`: every mounted `/v1` route -> its declared `required_scope` marker
  (`null` for the routes exempt from scope declaration).
- `scope_min_role`, `implied`: copies of `SCOPE_MIN_ROLE` and `IMPLIED_SCOPES`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.routing import APIRoute
from tamtree_server.app import create_app
from tamtree_server.authz import ROLE_ORDER, STUDIO_AUTHZ_MATRIX, role_at_least
from tamtree_server.key_scopes import IMPLIED_SCOPES, SCOPE_MIN_ROLE

_TARGET = (
    Path(__file__).resolve().parent.parent / "packages/server/tests/fixtures/authz_snapshot.json"
)


def _routes() -> list[APIRoute]:
    routes: list[APIRoute] = []
    for route in create_app().routes:
        if isinstance(route, APIRoute):
            routes.append(route)
        elif hasattr(route, "original_router"):  # FastAPI _IncludedRouter
            routes.extend(r for r in route.original_router.routes if isinstance(r, APIRoute))
    return routes


def build() -> dict[str, object]:
    roles = sorted(ROLE_ORDER, key=ROLE_ORDER.__getitem__)
    api = {
        f"{method} {path}": [role for role in roles if role_at_least(role, minimum)]
        for (method, path), minimum in sorted(STUDIO_AUTHZ_MATRIX.items())
    }
    v1: dict[str, str | None] = {}
    for route in _routes():
        if not route.path_format.startswith("/v1"):
            continue
        declared = [
            required
            for dep in route.dependencies
            if (required := getattr(dep.dependency, "required_scope", None)) is not None
        ]
        for method in sorted((route.methods or set()) - {"HEAD", "OPTIONS"}):
            v1[f"{method} {route.path_format}"] = declared[0] if declared else None
    return {
        "_header": (
            "Generated once by scripts/gen_authz_snapshot.py at the authz-framework"
            " branch point (A0). Never regenerate after task A1: it is the parity"
            " baseline for test_authz_snapshot.py."
        ),
        "api": api,
        "v1": dict(sorted(v1.items())),
        "scope_min_role": dict(SCOPE_MIN_ROLE),
        "implied": {k: list(v) for k, v in IMPLIED_SCOPES.items()},
    }


def main() -> int:
    if _TARGET.exists() and "--force" not in sys.argv:
        print(f"{_TARGET} exists; it is a frozen baseline (pass --force only before A1)")
        return 1
    _TARGET.parent.mkdir(parents=True, exist_ok=True)
    _TARGET.write_text(json.dumps(build(), indent=2) + "\n")
    print(f"wrote {_TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
