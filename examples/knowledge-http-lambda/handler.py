"""A Lambda fronting an Amazon Bedrock Knowledge Base with the knowledge HTTP contract.

Deploy behind a Lambda function URL (see `template.sam.yaml`) and point a knowledge
base on the core `http` provider at that URL. The knowledge stays in Bedrock;
Tamtree sends a query and reads back chunks.

Implements `POST /search` and `GET /health`. Ingestion is Bedrock's own (its data
sources sync from S3, SharePoint, Confluence…), so `GET /capabilities` declares
search only, and privacy erase is done at the data source.

Environment:

- `KNOWLEDGE_BASE_ID` — the Bedrock knowledge base to search (required).
- `KNOWLEDGE_TOKEN` — require `Authorization: Bearer <token>` (strongly advised:
  a function URL with `AuthType: NONE` is public).

Tenancy: one Lambda fronts one Bedrock knowledge base. `workspace_id` and
`kb_id` are checked against `ALLOWED_KB_IDS` when it is set, so a function URL
shared by mistake cannot be searched from another workspace's KB.
"""

from __future__ import annotations

import hmac
import json
import os
from typing import Any

import boto3

_client = boto3.client("bedrock-agent-runtime")


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    token = os.environ.get("KNOWLEDGE_TOKEN", "")
    offered = (event.get("headers") or {}).get("authorization", "")
    if token and not hmac.compare_digest(offered, f"Bearer {token}"):
        return _reply(401, {"error": "bad token"})

    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")
    if method == "GET" and path == "/health":
        return _reply(200, {"ok": True, "detail": "bedrock knowledge base"})
    if method == "GET" and path == "/capabilities":
        return _reply(200, {"filters": True, "rerank": False})
    if method == "POST" and path == "/search":
        return _search(json.loads(event.get("body") or "{}"))
    return _reply(404, {"error": f"{method} {path} is not part of this service"})


def _search(body: dict[str, Any]) -> dict[str, Any]:
    allowed = {kb for kb in os.environ.get("ALLOWED_KB_IDS", "").split(",") if kb}
    if allowed and body.get("kb_id") not in allowed:
        return _reply(403, {"error": "this service does not back that knowledge base"})
    config: dict[str, Any] = {"numberOfResults": min(int(body.get("k") or 5), 50)}
    filters = body.get("filters") or {}
    if filters:
        clauses = [{"equals": {"key": key, "value": value}} for key, value in filters.items()]
        config["filter"] = clauses[0] if len(clauses) == 1 else {"andAll": clauses}
    try:
        result = _client.retrieve(
            knowledgeBaseId=os.environ["KNOWLEDGE_BASE_ID"],
            retrievalQuery={"text": body["query"]},
            retrievalConfiguration={"vectorSearchConfiguration": config},
        )
    except _client.exceptions.ThrottlingException:
        return _reply(503, {"error": "Bedrock is throttling; retry"})
    threshold = body.get("threshold")
    chunks = []
    for index, item in enumerate(result.get("retrievalResults", [])):
        score = float(item.get("score") or 0.0)
        if threshold is not None and score < threshold:
            continue
        uri = _uri(item.get("location") or {})
        metadata = item.get("metadata") or {}
        chunks.append(
            {
                "id": str(metadata.get("x-amz-bedrock-kb-chunk-id") or f"{uri}#{index}"),
                "document_id": uri,
                "document_title": uri.rsplit("/", 1)[-1],
                "text": item.get("content", {}).get("text", ""),
                "score": score,
                "metadata": {k: v for k, v in metadata.items() if not k.startswith("x-amz-")},
                "citation": {
                    "uri": uri,
                    "page": metadata.get("x-amz-bedrock-kb-document-page-number"),
                    "provider_doc_id": str(metadata.get("x-amz-bedrock-kb-source-uri") or uri),
                },
            }
        )
    return _reply(200, {"chunks": chunks})


def _uri(location: dict[str, Any]) -> str:
    for key in ("s3Location", "webLocation", "confluenceLocation", "sharePointLocation"):
        found = location.get(key) or {}
        if found.get("uri") or found.get("url"):
            return str(found.get("uri") or found.get("url"))
    return ""


def _reply(status: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body),
    }
