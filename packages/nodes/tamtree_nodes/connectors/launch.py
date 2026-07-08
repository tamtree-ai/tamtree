"""P5.6 launch connectors — programmatic nodes with cassette-tested HTTP/DB paths."""

from __future__ import annotations

import asyncio
import base64
from email.message import EmailMessage
from typing import Any, ClassVar
from urllib.parse import urlparse

import boto3  # type: ignore[import-untyped]
import psycopg
from tamtree_sdk import ExecutionContext, Item, ProgrammaticNode

from tamtree_nodes.connectors._helpers import bearer_token, connector_manifest, response_item

__all__ = [
    "GitHubCreateIssueNode",
    "GmailSendNode",
    "GoogleSheetsAppendNode",
    "NotionCreatePageNode",
    "PostgresQueryNode",
    "S3PutObjectNode",
    "SlackPostMessageNode",
    "TelegramSendMessageNode",
]


class SlackPostMessageNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.slack_post_message"
    manifest: ClassVar = connector_manifest(
        name="tamtree.slack_post_message",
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
                "description": 'JSON array of cell values, e.g. ["a", "b"]',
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


class S3PutObjectNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.s3_put_object"
    manifest: ClassVar = connector_manifest(
        name="tamtree.s3_put_object",
        display_name="S3 — Put object",
        description="Upload an object to an AWS S3 bucket.",
        credentials=[{"type": "aws_s3", "required": True}],
        params=[
            {"name": "bucket", "label": "Bucket", "type": "string", "required": True},
            {"name": "key", "label": "Object key", "type": "string", "required": True},
            {"name": "body", "label": "Body", "type": "string", "required": True},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        cred = await ctx.credential("aws_s3")
        # A custom endpoint (MinIO, a proxy, an SSRF pivot) bypasses ctx.http(),
        # so validate it under the same egress policy before connecting. AWS's
        # own regional endpoints (no endpoint_url) are trusted and skipped.
        endpoint_url = cred.get("endpoint_url") or None
        if endpoint_url:
            parsed = urlparse(endpoint_url)
            await ctx.validate_egress(parsed.hostname or "", parsed.port or 443)
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            bucket = ctx.param("bucket", item=item)
            key = ctx.param("key", item=item)
            body = str(ctx.param("body", item=item))

            def _upload(
                bucket_name: str = bucket,
                object_key: str = key,
                payload: str = body,
            ) -> dict[str, Any]:
                client = boto3.client(
                    "s3",
                    aws_access_key_id=cred.get("access_key_id"),
                    aws_secret_access_key=cred.get("secret_access_key"),
                    region_name=cred.get("region") or "us-east-1",
                    endpoint_url=endpoint_url,
                )
                client.put_object(
                    Bucket=bucket_name,
                    Key=object_key,
                    Body=payload.encode(),
                )
                return {"bucket": bucket_name, "key": object_key, "ok": True}

            result = await asyncio.to_thread(_upload)
            outputs.append(Item.model_validate({"json": result}))
        return {"main": outputs}


class PostgresQueryNode(ProgrammaticNode):
    name: ClassVar[str] = "tamtree.postgres_query"
    manifest: ClassVar = connector_manifest(
        name="tamtree.postgres_query",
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
