"""Send plan S3b: a node that says it can dry-run really does.

`supports_dry_run=True` is a promise the engine trusts: in a dry run it hands
the node `ctx.dry_run() == True` and nothing else stops a send. A node that
declares the flag but calls out anyway would send for real while the editor
says "Dry run". So every registered node that declares it is run here in
dry-run mode with a transport that fails on any request (and boto3 / record
writes trapped), and must report what it would have sent.

A new node with `supports_dry_run=True` fails `test_every_dry_run_node_has_a_fixture`
until it gets a fixture below — that is the point.
"""

from typing import Any

import pytest
from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk import Item
from tamtree_plugin_sdk.testing import FakeExecutionContext, InMemoryRecordSource, NodeTestKit


def _dry_run_nodes() -> dict[str, Any]:
    registry = PluginRegistry()
    registry.discover()
    return {
        name: impl
        for name, impl in registry.nodes().items()
        if impl.manifest.side_effecting and impl.manifest.supports_dry_run
    }


DRY_RUN_NODES = _dry_run_nodes()

# Nodes that call out over HTTP: params and credentials that reach the send.
HTTP_FIXTURES: dict[str, dict[str, Any]] = {
    "tamtree.http_request": {
        "params": {"method": "POST", "url": "https://api.example.com/orders", "body": {"a": 1}},
    },
    "tamtree.slack_post_message": {
        "params": {"channel": "#general", "text": "Hi"},
        "credentials": {"slack_api": {"token": "xoxb-test"}},
    },
    "tamtree.github_create_issue": {
        "params": {"owner": "acme", "repo": "app", "title": "Bug"},
        "credentials": {"github_api": {"token": "ghp_test"}},
    },
    "tamtree.telegram_send_message": {
        "params": {"chat_id": "123", "text": "Hi"},
        "credentials": {"telegram_bot": {"token": "123:abc"}},
    },
    "tamtree.notion_create_page": {
        "params": {"database_id": "db-1", "title": "Task"},
        "credentials": {"notion_api": {"token": "secret_test"}},
    },
    "tamtree.gmail_send": {
        "params": {"to": "alice@example.com", "subject": "Hi", "body": "Hello"},
        "credentials": {"google_api": {"access_token": "ya29.test"}},
    },
    "tamtree.google_sheets_append": {
        "params": {"spreadsheet_id": "sheet-1", "range": "Sheet1!A1", "values": ["a", "b"]},
        "credentials": {"google_api": {"access_token": "ya29.test"}},
    },
}

# Nodes that write through boto3: the client must never be built.
BOTO_FIXTURES: dict[str, dict[str, Any]] = {
    "tamtree.s3_put_object": {
        "params": {"bucket": "my-bucket", "key": "path/to/obj", "body": "hello"},
        "credentials": {
            "aws_s3": {"access_key_id": "AK", "secret_access_key": "SK", "region": "eu-west-1"}
        },
    },
}

# Nodes that write to a record source: the source must take no write.
RECORD_FIXTURES: dict[str, dict[str, Any]] = {
    "tamtree.records_add": {"fields": {"Title": "Matcha", "Status": "TODO"}},
    "tamtree.records_claim": {
        "filters": [{"column": "Status", "value": "TODO"}],
        "claim_column": "Status",
    },
    "tamtree.records_update": {
        "target": "match",
        "match_column": "Title",
        "match_value": "Coffee",
        "fields": {"Status": "DONE"},
    },
}

# Declared dry-run nodes not driven here, each with the reason. Reviewed, not a
# place to park a failing node.
EXCEPTIONS: dict[str, str] = {
    # A trigger starts runs from new records; its dry run is the claim it
    # would make, already covered by `records_claim` (same `claim` path).
    "tamtree.records_trigger": "polling trigger; its claim is records_claim's path",
}


def test_every_dry_run_node_has_a_fixture() -> None:
    covered = {*HTTP_FIXTURES, *BOTO_FIXTURES, *RECORD_FIXTURES, *EXCEPTIONS}
    missing = sorted(set(DRY_RUN_NODES) - covered)
    assert not missing, f"add a dry-run contract fixture for: {missing}"


@pytest.mark.parametrize("name", sorted(HTTP_FIXTURES))
async def test_http_node_dry_run_sends_nothing(name: str) -> None:
    fixture = HTTP_FIXTURES[name]
    kit = (
        NodeTestKit(type(DRY_RUN_NODES[name])())
        .params(**fixture["params"])
        .credentials(fixture.get("credentials", {}))
        .responses([])  # any request fails the test
        .dry_run()
    )
    outputs = await kit.run()
    assert kit.requests == [], f"{name} sent {kit.requests[0].method} {kit.requests[0].url}"
    assert kit.sent is not None, f"{name} reported no Sent record"
    for item in outputs.get("main", []):
        assert item.json_.get("status") == "dry_run", f"{name} output is not a placeholder"


@pytest.mark.parametrize("name", sorted(BOTO_FIXTURES))
async def test_boto_node_dry_run_builds_no_client(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError(f"{name} built a boto3 client in a dry run")

    monkeypatch.setattr("tamtree_nodes.connectors.launch.boto3.client", refuse)
    fixture = BOTO_FIXTURES[name]
    kit = (
        NodeTestKit(type(DRY_RUN_NODES[name])())
        .params(**fixture["params"])
        .credentials(fixture.get("credentials", {}))
        .responses([])
        .dry_run()
    )
    outputs = await kit.run()
    assert kit.requests == []
    assert kit.sent is not None, f"{name} reported no Sent record"
    for item in outputs.get("main", []):
        assert item.json_.get("status") == "dry_run", f"{name} output is not a placeholder"


@pytest.mark.parametrize("name", sorted(RECORD_FIXTURES))
async def test_record_node_dry_run_writes_nothing(name: str) -> None:
    source = InMemoryRecordSource(
        {"videos": [{"Title": "Coffee", "Status": "TODO", "Order": 1}]}
    )
    ctx = FakeExecutionContext(
        run_id="run_1",
        inputs={"main": [Item()]},
        params={"source": "memory", "location": {"table": "videos"}, **RECORD_FIXTURES[name]},
        record_sources={"memory": source},
        dry_run=True,
    )
    await type(DRY_RUN_NODES[name])().execute(ctx)
    assert source.writes == [], f"{name} wrote to the record source in a dry run"
    assert ctx.sent is not None, f"{name} reported no Sent record"
