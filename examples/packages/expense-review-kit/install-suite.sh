#!/usr/bin/env bash
# Install this package's eval suite (`eval-suite.yaml`) into the dev workspace.
#
# The `/v1` eval surface is deliberately read + run only (no create endpoint),
# so provisioning goes through the Studio eval-suites API — which validates each
# case's assertions against the WS4 catalog on the way in. Idempotent by suite
# name: a rerun leaves an existing suite and its cases untouched.
#
#   TAMTREE_URL   instance base URL      (default http://localhost:8000)
#   DEV_EMAIL     sandbox login          (default dev@tamtree.local)
#   DEV_PASSWORD  sandbox password       (default "tamtree dev sandbox")
#   PYTHON        interpreter with httpx + PyYAML — i.e. the instance venv's
#                 (default `python`; use ./.venv/bin/python from the repo root)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TAMTREE_URL="${TAMTREE_URL:-http://localhost:8000}"
DEV_EMAIL="${DEV_EMAIL:-dev@tamtree.local}"
DEV_PASSWORD="${DEV_PASSWORD:-tamtree dev sandbox}"
PYTHON="${PYTHON:-python}"

$PYTHON - "$TAMTREE_URL" "$HERE/eval-suite.yaml" "$DEV_EMAIL" "$DEV_PASSWORD" <<'PY'
import pathlib
import sys

import httpx
import yaml

base, spec_path, email, password = sys.argv[1:5]
spec = yaml.safe_load(pathlib.Path(spec_path).read_text())
# SEC-A4: state-changing /api/* requests must carry the CSRF header.
csrf = {"X-Tamtree-Client": "studio"}

with httpx.Client(base_url=base, timeout=30.0) as client:
    client.post("/api/auth/login", json={"email": email, "password": password},
                headers=csrf).raise_for_status()
    listing = client.get("/api/eval-suites", headers=csrf)
    listing.raise_for_status()
    if any(s["name"] == spec["name"] for s in listing.json()["items"]):
        print(f"eval suite {spec['name']!r} already present")
        sys.exit(0)
    created = client.post(
        "/api/eval-suites",
        json={"name": spec["name"], "description": spec.get("description", "")},
        headers=csrf,
    )
    created.raise_for_status()
    suite_id = created.json()["id"]
    for case in spec["cases"]:
        client.post(f"/api/eval-suites/{suite_id}/cases", json=case,
                    headers=csrf).raise_for_status()
    print(f"eval suite {spec['name']!r} created with {len(spec['cases'])} case(s)")
PY
