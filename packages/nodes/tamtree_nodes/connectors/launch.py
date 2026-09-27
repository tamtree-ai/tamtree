"""P5.6 launch connectors — programmatic nodes with cassette-tested HTTP/DB paths."""

from __future__ import annotations

import asyncio
import base64
from email.message import EmailMessage
from typing import Any, ClassVar
from urllib.parse import urlparse

import boto3  # type: ignore[import-untyped]
import psycopg
from tamtree_plugin_sdk import ExecutionContext, Item, ProgrammaticNode

from tamtree_nodes.connectors._helpers import (
    bearer_token,
    connector_manifest,
    response_item,
    response_port,
)

__all__ = [
    "GitHubCreateIssueNode",
    "GmailSendNode",
    "GoogleSheetsAppendNode",
    "NotionCreatePageNode",
    "PostgresQueryNode",
    "S3GetObjectNode",
    "S3ListObjectsNode",
    "S3PutObjectNode",
    "SlackPostMessageNode",
    "TelegramSendMessageNode",
]


class SlackPostMessageNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.slack_post_message"
    manifest: ClassVar = connector_manifest(
        name="tamtree.slack_post_message",
        outputs=[response_port()],
        display_name="Slack — Post message",
        description="Post a message to a Slack channel.",
        credentials=[{"type": "slack_api", "required": True}],
        params=[
            {"name": "channel", "label": "Channel", "type": "string", "required": True},
            {"name": "text", "label": "Message", "type": "string", "required": True},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        token = await bearer_token(ctx, "slack_api")
        client = ctx.http()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            response = await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "channel": ctx.param("channel", item=item),
                    "text": ctx.param("text", item=item),
                },
            )
            content_type = response.headers.get("content-type", "")
            body = response.json() if "json" in content_type else response.text
            outputs.append(response_item(status=response.status_code, body=body))
        return {"main": outputs}


class GitHubCreateIssueNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.github_create_issue"
    manifest: ClassVar = connector_manifest(
        name="tamtree.github_create_issue",
        outputs=[response_port()],
        display_name="GitHub — Create issue",
        description="Open an issue in a GitHub repository.",
        credentials=[{"type": "github_api", "required": True}],
        params=[
            {"name": "owner", "label": "Owner", "type": "string", "required": True},
            {"name": "repo", "label": "Repository", "type": "string", "required": True},
            {"name": "title", "label": "Title", "type": "string", "required": True},
            {"name": "body", "label": "Body", "type": "string", "default": ""},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        token = await bearer_token(ctx, "github_api")
        client = ctx.http()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            owner = ctx.param("owner", item=item)
            repo = ctx.param("repo", item=item)
            response = await client.post(
                f"https://api.github.com/repos/{owner}/{repo}/issues",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github+json",
                },
                json={
                    "title": ctx.param("title", item=item),
                    "body": ctx.param("body", item=item) or "",
                },
            )
            body = response.json() if response.content else response.text
            outputs.append(response_item(status=response.status_code, body=body))
        return {"main": outputs}


class TelegramSendMessageNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.telegram_send_message"
    manifest: ClassVar = connector_manifest(
        name="tamtree.telegram_send_message",
        outputs=[response_port()],
        display_name="Telegram — Send message",
        description="Send a text message with a Telegram bot.",
        credentials=[{"type": "telegram_bot", "required": True}],
        params=[
            {"name": "chat_id", "label": "Chat ID", "type": "string", "required": True},
            {"name": "text", "label": "Message", "type": "string", "required": True},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        token = await bearer_token(ctx, "telegram_bot")
        client = ctx.http()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            response = await client.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={
                    "chat_id": ctx.param("chat_id", item=item),
                    "text": ctx.param("text", item=item),
                },
            )
            body = response.json() if response.content else response.text
            outputs.append(response_item(status=response.status_code, body=body))
        return {"main": outputs}


class NotionCreatePageNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.notion_create_page"
    manifest: ClassVar = connector_manifest(
        name="tamtree.notion_create_page",
        outputs=[response_port()],
        display_name="Notion — Create page",
        description="Create a page in a Notion database.",
        credentials=[{"type": "notion_api", "required": True}],
        params=[
            {"name": "database_id", "label": "Database ID", "type": "string", "required": True},
            {"name": "title", "label": "Title", "type": "string", "required": True},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        token = await bearer_token(ctx, "notion_api")
        client = ctx.http()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            title = str(ctx.param("title", item=item))
            response = await client.post(
                "https://api.notion.com/v1/pages",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Notion-Version": "2022-06-28",
                },
                json={
                    "parent": {"database_id": ctx.param("database_id", item=item)},
                    "properties": {
                        "Name": {"title": [{"text": {"content": title}}]},
                    },
                },
            )
            body = response.json() if response.content else response.text
            outputs.append(response_item(status=response.status_code, body=body))
        return {"main": outputs}


class GoogleSheetsAppendNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.google_sheets_append"
    manifest: ClassVar = connector_manifest(
        name="tamtree.google_sheets_append",
        outputs=[response_port()],
        display_name="Google Sheets — Append row",
        description="Append a row of values to a spreadsheet.",
        credentials=[{"type": "google_api", "required": True}],
        params=[
            {
                "name": "spreadsheet_id",
                "label": "Spreadsheet ID",
                "type": "string",
                "required": True,
            },
            {"name": "range", "label": "Range", "type": "string", "default": "Sheet1!A1"},
            {
                "name": "values",
                "label": "Row values",
                "type": "json",
                "default": [],
                "description": (
                    "One cell per column, in the order they appear in the sheet."
                    " A cell can be an expression, so a row can carry data from"
                    " an earlier step."
                ),
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        token = await bearer_token(ctx, "google_api")
        client = ctx.http()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            spreadsheet_id = ctx.param("spreadsheet_id", item=item)
            range_a1 = ctx.param("range", item=item) or "Sheet1!A1"
            values = ctx.param("values", item=item) or []
            if not isinstance(values, list):
                raise ValueError("'values' must resolve to a JSON array")
            response = await client.post(
                f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/"
                f"{range_a1}:append",
                params={"valueInputOption": "USER_ENTERED"},
                headers={"Authorization": f"Bearer {token}"},
                json={"values": [values]},
            )
            body = response.json() if response.content else response.text
            outputs.append(response_item(status=response.status_code, body=body))
        return {"main": outputs}


class GmailSendNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.gmail_send"
    manifest: ClassVar = connector_manifest(
        name="tamtree.gmail_send",
        outputs=[response_port()],
        display_name="Gmail — Send email",
        description="Send an email through the Gmail API (OAuth2).",
        credentials=[{"type": "google_api", "required": True}],
        params=[
            {"name": "to", "label": "To", "type": "string", "required": True},
            {"name": "subject", "label": "Subject", "type": "string", "required": True},
            {"name": "body", "label": "Body", "type": "string", "required": True},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        token = await bearer_token(ctx, "google_api")
        client = ctx.http()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            message = EmailMessage()
            message["To"] = ctx.param("to", item=item)
            message["Subject"] = ctx.param("subject", item=item)
            message.set_content(ctx.param("body", item=item))
            raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
            response = await client.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={"Authorization": f"Bearer {token}"},
                json={"raw": raw},
            )
            body = response.json() if response.content else response.text
            outputs.append(response_item(status=response.status_code, body=body))
        return {"main": outputs}


async def _s3_endpoint(ctx: ExecutionContext, cred: Any) -> str | None:
    """A custom endpoint (MinIO, a proxy, an SSRF pivot) bypasses `ctx.http()`,
    so validate it under the same egress policy before connecting. AWS's own
    regional endpoints (no `endpoint_url`) are trusted and skipped. Returns the
    endpoint to pass to `boto3.client` (`None` for AWS-native)."""
    endpoint_url = cred.get("endpoint_url") or None
    if endpoint_url:
        parsed = urlparse(endpoint_url)
        await ctx.validate_egress(parsed.hostname or "", parsed.port or 443)
    return endpoint_url


#: A `list_objects_v2` page is 1000 keys; the paginator walks pages, so this is
#: only the per-request size.
_S3_PAGE_SIZE = 1000

#: Total objects one List-objects step may emit. High enough that no ordinary
#: bucket meets it, low enough that a mistyped prefix cannot produce a
#: million-item step output.
MAX_LIST_OBJECTS = 10_000


def _s3_client(cred: Any, endpoint_url: str | None) -> Any:
    """Build a boto3 S3 client from an `aws_s3` credential. Constructed inside
    the worker thread by every S3 node (boto3 is sync) so the three nodes share
    one credential-handling path (Gap D)."""
    return boto3.client(
        "s3",
        aws_access_key_id=cred.get("access_key_id"),
        aws_secret_access_key=cred.get("secret_access_key"),
        region_name=cred.get("region") or "us-east-1",
        endpoint_url=endpoint_url,
    )


class S3PutObjectNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.s3_put_object"
    manifest: ClassVar = connector_manifest(
        name="tamtree.s3_put_object",
        outputs=[
            {
                "name": "main",
                # `ok` is the upload's acknowledgement; the object's bytes are
                # already gone by then, so there is nothing else to say.
                "output_schema": {
                    "type": "object",
                    "properties": {
                        "bucket": {"type": "string"},
                        "key": {"type": "string"},
                        "ok": {"type": "boolean"},
                    },
                    "required": ["bucket", "key", "ok"],
                },
            }
        ],
        display_name="S3 — Put object",
        description="Upload an object to an AWS S3 bucket.",
        credentials=[{"type": "aws_s3", "required": True}],
        params=[
            {"name": "bucket", "label": "Bucket", "type": "string", "required": True},
            {"name": "key", "label": "Object key", "type": "string", "required": True},
            {"name": "body", "label": "Body", "type": "string"},
            {
                "name": "binary_property",
                "label": "Upload file from attachment",
                "type": "string",
                "description": (
                    "Upload an input item's binary attachment as the object body "
                    "(for generated media / BYO-bucket). Overrides the text body when set."
                ),
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        cred = await ctx.credential("aws_s3")
        endpoint_url = await _s3_endpoint(ctx, cred)
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            bucket = ctx.param("bucket", item=item)
            key = ctx.param("key", item=item)
            # Egress: a binary attachment becomes the object body (Gap D upload
            # path); its MIME rides ContentType. Otherwise the text `body` param.
            binary_prop = ctx.param("binary_property", item=item)
            content_type: str | None = None
            if binary_prop:
                ref = (item.binary or {}).get(str(binary_prop))
                if ref is None:
                    raise ValueError(f"no binary attachment {binary_prop!r} on the input item")
                payload = await ctx.get_binary(ref)
                content_type = ref.mime_type
            else:
                body = ctx.param("body", item=item)
                if body is None:
                    raise ValueError("provide 'body' or 'binary_property'")
                payload = str(body).encode()

            def _upload(
                bucket_name: str = bucket,
                object_key: str = key,
                data: bytes = payload,
                ctype: str | None = content_type,
            ) -> dict[str, Any]:
                client = _s3_client(cred, endpoint_url)
                extra = {"ContentType": ctype} if ctype else {}
                client.put_object(Bucket=bucket_name, Key=object_key, Body=data, **extra)
                return {"bucket": bucket_name, "key": object_key, "ok": True}

            result = await asyncio.to_thread(_upload)
            outputs.append(Item.model_validate({"json": result}))
        return {"main": outputs}


class S3GetObjectNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.s3_get_object"
    manifest: ClassVar = connector_manifest(
        name="tamtree.s3_get_object",
        outputs=[
            {
                "name": "main",
                # The bytes ride the item's `binary`, which is not part of the
                # json contract — what a later step maps from is this.
                "output_schema": {
                    "type": "object",
                    "properties": {
                        "bucket": {"type": "string"},
                        "key": {"type": "string"},
                        "size_bytes": {"type": "integer"},
                    },
                    "required": ["bucket", "key", "size_bytes"],
                },
            }
        ],
        display_name="S3 — Get object",
        description="Download an object from an AWS S3 bucket as a binary attachment.",
        credentials=[{"type": "aws_s3", "required": True}],
        params=[
            {"name": "bucket", "label": "Bucket", "type": "string", "required": True},
            {"name": "key", "label": "Object key", "type": "string", "required": True},
            {
                "name": "output_binary_property",
                "label": "Save file as",
                "type": "string",
                "default": "data",
                "description": "Attachment name to store the downloaded object under.",
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        cred = await ctx.credential("aws_s3")
        endpoint_url = await _s3_endpoint(ctx, cred)
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            bucket = ctx.param("bucket", item=item)
            key = ctx.param("key", item=item)
            out_prop = str(ctx.param("output_binary_property", item=item) or "data")

            def _download(bucket_name: str = bucket, object_key: str = key) -> tuple[bytes, str]:
                client = _s3_client(cred, endpoint_url)
                response = client.get_object(Bucket=bucket_name, Key=object_key)
                data: bytes = response["Body"].read()
                ctype = response.get("ContentType") or "application/octet-stream"
                return data, ctype

            data, ctype = await asyncio.to_thread(_download)
            # Bytes graduate into the workspace binary store as a ref (§6.2) so a
            # downstream Save Asset persists them; no bytes ride in the item JSON.
            ref = await ctx.put_binary(data, ctype)
            outputs.append(
                Item.model_validate(
                    {
                        "json": {"bucket": bucket, "key": key, "size_bytes": len(data)},
                        "binary": {out_prop: ref},
                    }
                )
            )
        return {"main": outputs}


class S3ListObjectsNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.s3_list_objects"
    manifest: ClassVar = connector_manifest(
        name="tamtree.s3_list_objects",
        outputs=[
            {
                "name": "main",
                "output_schema": {
                    "type": "object",
                    "properties": {
                        "bucket": {"type": "string"},
                        "key": {"type": "string"},
                        "size_bytes": {"type": "integer"},
                        "etag": {"type": "string"},
                        # ISO-8601, and `null` when S3 omits it — so it is
                        # declared without a type rather than as a string that
                        # sometimes is not one.
                        "last_modified": {},
                    },
                    "required": ["bucket", "key"],
                },
            }
        ],
        display_name="S3 — List objects",
        description="List objects in an AWS S3 bucket, optionally under a key prefix.",
        credentials=[{"type": "aws_s3", "required": True}],
        params=[
            {"name": "bucket", "label": "Bucket", "type": "string", "required": True},
            {"name": "prefix", "label": "Key prefix", "type": "string", "default": ""},
            {
                "name": "max_keys",
                "label": "Max objects",
                "type": "number",
                "default": 1000,
                "description": (
                    f"Stop after this many objects (hard cap {MAX_LIST_OBJECTS:,}). "
                    "Pages are followed automatically, so this is a total, not a page size."
                ),
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        cred = await ctx.credential("aws_s3")
        endpoint_url = await _s3_endpoint(ctx, cred)
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            bucket = ctx.param("bucket", item=item)
            prefix = str(ctx.param("prefix", item=item) or "")
            # A total across pages, not a page size. `list_objects_v2` returns at
            # most 1000 keys per call, and this node used to clamp to that and
            # stop — so a bucket of 1001 documents listed 1000 of them and
            # reported success. The paginator below follows continuation tokens;
            # the cap is what stops a mistyped prefix walking a data lake.
            max_keys = max(1, min(int(ctx.param("max_keys", item=item) or 1000), MAX_LIST_OBJECTS))

            def _list(
                bucket_name: str = bucket, key_prefix: str = prefix, limit: int = max_keys
            ) -> list[dict[str, Any]]:
                client = _s3_client(cred, endpoint_url)
                paginator = client.get_paginator("list_objects_v2")
                found: list[dict[str, Any]] = []
                for page in paginator.paginate(
                    Bucket=bucket_name,
                    Prefix=key_prefix,
                    PaginationConfig={"PageSize": _S3_PAGE_SIZE},
                ):
                    for obj in page.get("Contents", []):
                        found.append(obj)
                        if len(found) >= limit:
                            return found
                return found

            for obj in await asyncio.to_thread(_list):
                last_modified = obj.get("LastModified")
                outputs.append(
                    Item.model_validate(
                        {
                            "json": {
                                "bucket": bucket,
                                "key": obj.get("Key"),
                                "size_bytes": obj.get("Size"),
                                "etag": obj.get("ETag"),
                                "last_modified": (
                                    last_modified.isoformat() if last_modified is not None else None
                                ),
                            }
                        }
                    )
                )
        return {"main": outputs}


class PostgresQueryNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.postgres_query"
    manifest: ClassVar = connector_manifest(
        name="tamtree.postgres_query",
        outputs=[
            {
                "name": "main",
                # One item carrying every row: the row shape is the caller's
                # SQL, which no manifest can know, so `rows` is declared as an
                # array of unknowns rather than guessed at.
                "output_schema": {
                    "type": "object",
                    "properties": {"rows": {"type": "array"}},
                    "required": ["rows"],
                },
            }
        ],
        display_name="Postgres — Run query",
        description="Execute a read-only SQL query against Postgres.",
        credentials=[{"type": "postgres", "required": True}],
        params=[
            {"name": "query", "label": "SQL", "type": "string", "required": True},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        cred = await ctx.credential("postgres")
        # psycopg connects directly (never ctx.http()), so the host would
        # otherwise skip the SSRF layer — validate it under the same policy
        # before connecting so an internal/metadata host is refused.
        port = cred.get("port") or 5432
        await ctx.validate_egress(str(cred.get("host") or ""), int(port))
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            query = str(ctx.param("query", item=item))
            # Friendly early error only — a leading verb we can't run read-only
            # is almost always a mistake. The real guard is the READ ONLY
            # transaction below: Postgres itself rejects any write the query
            # (or a CTE / trailing statement inside it) attempts, so a clever
            # `WITH x AS (DELETE …)` never gets past the server.
            lowered = query.lstrip().lower()
            if not (lowered.startswith("select") or lowered.startswith("with")):
                raise ValueError("only read-only SELECT queries are allowed")

            def _run(sql: str = query) -> list[dict[str, Any]]:
                conninfo = (
                    f"host={cred.get('host')} port={cred.get('port', '5432')} "
                    f"dbname={cred.get('database')} user={cred.get('username')} "
                    f"password={cred.get('password')}"
                )
                # `read_only=True` makes Postgres open the transaction with
                # SET TRANSACTION READ ONLY, so any write is rejected by the
                # server. psycopg's extended-protocol `execute` also sends a
                # single command, so a `SELECT …; DROP …` is rejected too.
                with psycopg.connect(conninfo) as conn:
                    conn.read_only = True
                    with conn.cursor() as cur:
                        cur.execute(sql)
                        columns = [desc.name for desc in cur.description or []]
                        rows = cur.fetchall()
                return [dict(zip(columns, row, strict=False)) for row in rows]

            rows = await asyncio.to_thread(_run)
            outputs.append(Item.model_validate({"json": {"rows": rows}}))
        return {"main": outputs}
