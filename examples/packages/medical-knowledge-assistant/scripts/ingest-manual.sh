#!/usr/bin/env bash
# Ingest a Merck Manual PDF into this package's `merck-manual` knowledge base.
#
# The template ships the KB config-only (§17.9 — and the copyright-safe answer,
# since the manual is a proprietary reference, not something this repo can
# carry). This script is the "ingest your own" half of that rule: it uploads
# a PDF you already have the rights to, from wherever you keep it, into the
# KB the template installed. It does not fetch or embed a copy of the manual
# itself anywhere in this repo.
#
#   TAMTREE_URL     instance base URL      (default http://localhost:8000)
#   DEV_EMAIL       sandbox login          (default dev@tamtree.local)
#   DEV_PASSWORD    sandbox password       (default "tamtree dev sandbox")
#   MANUAL_PDF_PATH path to the PDF to ingest — required, no default: this
#                   script never assumes where (or whether) you have a copy
#   PYTHON          interpreter with httpx — i.e. the instance venv's
#                   (default `python`; use ./.venv/bin/python from the repo root)
#
# Usage:
#   MANUAL_PDF_PATH=/path/to/manual.pdf scripts/ingest-manual.sh
set -euo pipefail

TAMTREE_URL="${TAMTREE_URL:-http://localhost:8000}"
DEV_EMAIL="${DEV_EMAIL:-dev@tamtree.local}"
DEV_PASSWORD="${DEV_PASSWORD:-tamtree dev sandbox}"
PYTHON="${PYTHON:-python}"

if [ -z "${MANUAL_PDF_PATH:-}" ]; then
  echo "MANUAL_PDF_PATH is required — point it at a Merck Manual PDF you have the rights to." >&2
  exit 1
fi
if [ ! -f "$MANUAL_PDF_PATH" ]; then
  echo "no file at MANUAL_PDF_PATH=$MANUAL_PDF_PATH" >&2
  exit 1
fi

$PYTHON - "$TAMTREE_URL" "$DEV_EMAIL" "$DEV_PASSWORD" "$MANUAL_PDF_PATH" <<'PY'
import base64
import pathlib
import sys
import time

import httpx

base, email, password, pdf_path = sys.argv[1:5]
# SEC-A4: state-changing /api/* requests must carry the CSRF header.
csrf = {"X-Tamtree-Client": "studio"}
path = pathlib.Path(pdf_path)

with httpx.Client(base_url=base, timeout=120.0) as client:
    client.post("/api/auth/login", json={"email": email, "password": password},
                headers=csrf).raise_for_status()

    kbs = client.get("/api/knowledge-bases", headers=csrf)
    kbs.raise_for_status()
    # `tamtree template install` stores a resource's `display_name` (when set)
    # as the row's `name` column, not `metadata.name` — the latter is only the
    # in-package cross-reference slug (template_io.py: `_display_name()`). This
    # package's KB resource sets `display_name: Merck Manual`, so that is the
    # name that actually lands on the installed row, not "merck-manual".
    kb = next((k for k in kbs.json()["items"] if k["name"] == "Merck Manual"), None)
    if kb is None:
        print("no 'Merck Manual' knowledge base found — install the template first", file=sys.stderr)
        sys.exit(1)
    kb_id = kb["id"]

    existing = client.get(f"/api/knowledge-bases/{kb_id}/documents", headers=csrf)
    existing.raise_for_status()
    if any(d["title"] == path.name or d.get("uri") == path.name for d in existing.json()["items"]):
        print(f"{path.name!r} is already a document in merck-manual — nothing to do")
        sys.exit(0)

    print(f"reading {path} ({path.stat().st_size / 1_000_000:.1f} MB)...")
    content_b64 = base64.b64encode(path.read_bytes()).decode("ascii")

    print("uploading (this can take a while for a multi-thousand-page manual)...")
    created = client.post(
        f"/api/knowledge-bases/{kb_id}/documents",
        json={
            "source_kind": "upload",
            "content_base64": content_b64,
            "filename": path.name,
            "mime_type": "application/pdf",
            "title": path.name,
        },
        headers=csrf,
    )
    created.raise_for_status()
    doc = created.json()
    doc_id = doc["id"]
    print(f"document {doc_id} created, status={doc['status']!r} — ingestion runs on the "
          "tamtree-system worker (KbIngestWorkflow); poll status from the Knowledge page, "
          "or GET /api/knowledge-bases/{kb_id}/documents to watch it move to 'ready'.")
PY
