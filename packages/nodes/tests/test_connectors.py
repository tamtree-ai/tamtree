"""P5.6 launch connector contract tests."""

import httpx
from tamtree_nodes.connectors.launch import (
    GitHubCreateIssueNode,
    GoogleSheetsAppendNode,
    NotionCreatePageNode,
    SlackPostMessageNode,
    TelegramSendMessageNode,
)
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
