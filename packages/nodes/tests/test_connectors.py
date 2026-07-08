"""P5.6 launch connector contract tests."""

import httpx
import pytest
from tamtree_nodes.connectors.launch import (
    GitHubCreateIssueNode,
    GoogleSheetsAppendNode,
    NotionCreatePageNode,
    PostgresQueryNode,
    S3PutObjectNode,
    SlackPostMessageNode,
    TelegramSendMessageNode,
)
from tamtree_sdk.http_client import EgressPolicyError
from tamtree_sdk.testing import NodeTestKit


async def test_slack_post_message() -> None:
    kit = (
        NodeTestKit(SlackPostMessageNode())
        .params(channel="#general", text="Hello")
        .credentials({"slack_api": {"token": "xoxb-test"}})
        .responses([httpx.Response(200, json={"ok": True, "ts": "1.0"})])
    )
    outputs = await kit.run()
    kit.assert_request(
        0,
        method="POST",
        url="https://slack.com/api/chat.postMessage",
        json_body={"channel": "#general", "text": "Hello"},
    )
    assert outputs["main"][0].json_["body"]["ok"] is True


async def test_github_create_issue() -> None:
    kit = (
        NodeTestKit(GitHubCreateIssueNode())
        .params(owner="acme", repo="app", title="Bug", body="Details")
        .credentials({"github_api": {"token": "ghp_test"}})
        .responses([httpx.Response(201, json={"number": 42})])
    )
    outputs = await kit.run()
    kit.assert_request(0, method="POST", url="https://api.github.com/repos/acme/app/issues")
    assert outputs["main"][0].json_["body"]["number"] == 42


async def test_telegram_send_message() -> None:
    kit = (
        NodeTestKit(TelegramSendMessageNode())
        .params(chat_id="123", text="Hi")
        .credentials({"telegram_bot": {"token": "123:abc"}})
        .responses([httpx.Response(200, json={"ok": True})])
    )
    await kit.run()
    assert str(kit.requests[0].url).endswith("/sendMessage")


async def test_notion_create_page() -> None:
    kit = (
        NodeTestKit(NotionCreatePageNode())
        .params(database_id="db-1", title="Task")
        .credentials({"notion_api": {"token": "secret_test"}})
        .responses([httpx.Response(200, json={"id": "page-1"})])
    )
    outputs = await kit.run()
    assert outputs["main"][0].json_["body"]["id"] == "page-1"


async def test_google_sheets_append() -> None:
    kit = (
        NodeTestKit(GoogleSheetsAppendNode())
        .params(spreadsheet_id="sheet-1", range="Sheet1!A1", values=["a", "b"])
        .credentials({"google_api": {"access_token": "ya29.test"}})
        .responses([httpx.Response(200, json={"updates": {"updatedRows": 1}})])
    )
    outputs = await kit.run()
    assert outputs["main"][0].json_["body"]["updates"]["updatedRows"] == 1


# -- egress policy for non-HTTP connectors (SEC-C1/C2) --------------------


async def test_postgres_query_rejects_internal_host() -> None:
    kit = (
        NodeTestKit(PostgresQueryNode())
        .params(query="SELECT 1")
        .credentials(
            {
                "postgres": {
                    "host": "169.254.169.254",
                    "port": "5432",
                    "database": "db",
                    "username": "u",
                    "password": "p",
                }
            }
        )
        .egress(block_private=True)
    )
    with pytest.raises(EgressPolicyError, match="blocked"):
        await kit.run()


async def test_s3_put_object_rejects_internal_endpoint() -> None:
    kit = (
        NodeTestKit(S3PutObjectNode())
        .params(bucket="b", key="k", body="x")
        .credentials(
            {
                "aws_s3": {
                    "access_key_id": "a",
                    "secret_access_key": "s",
                    "endpoint_url": "http://169.254.169.254:9000",
                }
            }
        )
        .egress(block_private=True)
    )
    with pytest.raises(EgressPolicyError, match="blocked"):
        await kit.run()
