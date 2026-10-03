"""§17.13 the Cloud Function step's studio lookups: the function picker and the
AWS setup screen — plus the role template they hand out, and the `aws_role`
connection test."""

import uuid
from collections.abc import AsyncIterator
from typing import Any, ClassVar

import httpx
import pytest
import yaml
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk import (
    FunctionConnection,
    FunctionPage,
    FunctionRef,
    FunctionSummary,
    FunctionTrustError,
    ProviderLimits,
)
from tamtree_plugin_sdk.groups import GROUP_FUNCTION_PROVIDERS
from tamtree_server import functions_api
from tamtree_server.app import create_app
from tamtree_server.auth import AuthDeps
from tamtree_server.credentials import configure as configure_credentials
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.v1 import V1Deps

CSRF = {"X-Tamtree-Client": "studio"}
ROLE = "arn:aws:iam::123456789012:role/tamtree-functions"


class FakeProvider:
    """Lists what it is told to, counts how often it is asked, and can refuse."""

    name: ClassVar[str] = "fake"
    credential_types: ClassVar[tuple[str, ...]] = ("https_function",)
    calls = 0
    refuse = False

    def limits(self) -> ProviderLimits:
        return ProviderLimits(
            sync_max_s=300,
            request_max_bytes=10,
            reply_max_bytes=10,
            wait_modes=frozenset({"result"}),
        )

    async def list_functions(
        self, conn: FunctionConnection, *, region: str | None, cursor: str | None
    ) -> FunctionPage:
        FakeProvider.calls += 1
        if FakeProvider.refuse:
            raise FunctionTrustError("AWS refused", missing="lambda:ListFunctions")
        assert conn.fields["url"] == "https://fn.example.com"
        return FunctionPage(
            functions=[
                FunctionSummary(
                    ref=FunctionRef(name="tamtree-resize"),
                    label="tamtree-resize",
                    runtime="python3.12",
                    timeout_s=900,
                )
            ],
            next_cursor="p2",
        )

    async def describe(self, conn: FunctionConnection, ref: FunctionRef) -> FunctionSummary:
        raise NotImplementedError

    async def invoke(self, *args: Any) -> Any:
        raise NotImplementedError

    async def poll(self, *args: Any) -> Any:
        raise NotImplementedError


@pytest.fixture
def app(app_engine: AsyncEngine) -> FastAPI:
    crypto = EnvelopeCrypto(b"\x0a" * 32)
    configure_credentials(engine=app_engine, crypto=crypto)
    registry = PluginRegistry()
    registry.discover()
    registry.register(GROUP_FUNCTION_PROVIDERS, "fake", FakeProvider(), plugin="test")
    FakeProvider.calls, FakeProvider.refuse = 0, False
    functions_api._list_cache.clear()
    return create_app(
        V1Deps(db=app_engine, registry=registry, workspace_id=str(uuid.uuid4()), crypto=crypto),
        auth=AuthDeps(db=app_engine, jwt_secret="functions-test-secret-0123456789abcdef"),
    )


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        register = await api.post(
            "/api/auth/register",
            json={
                "name": "Functions Tester",
                "email": f"fn-{uuid.uuid4().hex[:10]}@example.com",
                "password": "correct horse ok",
            },
            headers=CSRF,
        )
        assert register.status_code == 201, register.text
        yield api


async def _credential(api: httpx.AsyncClient, type_: str, data: dict[str, str]) -> str:
    response = await api.post(
        "/api/credentials",
        json={"name": f"c-{uuid.uuid4().hex[:6]}", "type": type_, "data": data},
        headers=CSRF,
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


# -- the function picker -------------------------------------------------------


async def test_the_picker_lists_a_connections_functions(client: httpx.AsyncClient) -> None:
    cid = await _credential(client, "https_function", {"url": "https://fn.example.com"})
    page = (
        await client.get("/api/functions/list", params={"credential_id": cid, "provider": "fake"})
    ).json()
    assert page["options"] == [
        {
            "value": "tamtree-resize",
            "label": "tamtree-resize",
            "description": "python3.12 · runs up to 900 s",
        }
    ]
    assert page["next_cursor"] == "p2"
    assert page["error"] is None


async def test_a_page_is_cached_so_the_control_plane_is_not_hammered(
    client: httpx.AsyncClient,
) -> None:
    cid = await _credential(client, "https_function", {"url": "https://fn.example.com"})
    params = {"credential_id": cid, "provider": "fake"}
    for _ in range(3):
        await client.get("/api/functions/list", params=params)
    assert FakeProvider.calls == 1


async def test_a_refusal_is_a_sentence_not_an_error_status(client: httpx.AsyncClient) -> None:
    """The picker must still leave the free-text field usable."""
    FakeProvider.refuse = True
    cid = await _credential(client, "https_function", {"url": "https://fn.example.com"})
    response = await client.get(
        "/api/functions/list", params={"credential_id": cid, "provider": "fake"}
    )
    assert response.status_code == 200
    assert response.json()["options"] == []
    assert "AWS refused" in response.json()["error"]


async def test_the_wrong_kind_of_connection_is_refused(client: httpx.AsyncClient) -> None:
    cid = await _credential(client, "aws_role", {"role_arn": ROLE})
    response = await client.get(
        "/api/functions/list", params={"credential_id": cid, "provider": "fake"}
    )
    assert response.status_code == 422


# -- the AWS setup screen ------------------------------------------------------


async def test_setup_hands_out_the_external_id_principal_and_one_click_link(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_AWS_PRINCIPAL_ARN", "arn:aws:iam::999999999999:role/tamtree")
    monkeypatch.setenv("TAMTREE_AWS_TEMPLATE_URL", "https://s3.amazonaws.com/b/role.yaml")
    cid = await _credential(client, "aws_role", {"role_arn": ROLE})
    setup = (await client.get("/api/functions/aws/setup", params={"credential_id": cid})).json()
    assert setup["external_id"].startswith("tamtree-")
    assert setup["principal_arn"] == "arn:aws:iam::999999999999:role/tamtree"
    assert "quickcreate" in setup["quick_create_url"]
    assert f"param_ExternalId={setup['external_id']}" in setup["quick_create_url"]
    assert f"ExternalId={setup['external_id']}" in setup["cli_command"]
    # Named per connection, so a `tamtree-*` AssumeRole policy matches it and a
    # second connection in the same account does not collide with the first.
    name = f"tamtree-functions-{setup['external_id'].removeprefix('tamtree-')[:8]}"
    assert f"param_RoleName={name}" in setup["quick_create_url"]
    assert f"stackName={name}" in setup["quick_create_url"]
    assert f"RoleName={name}" in setup["cli_command"]
    assert "CAPABILITY_NAMED_IAM" in setup["cli_command"]


async def test_without_a_published_template_setup_offers_the_body_instead(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_AWS_PRINCIPAL_ARN", "arn:aws:iam::999999999999:role/tamtree")
    monkeypatch.delenv("TAMTREE_AWS_TEMPLATE_URL", raising=False)
    cid = await _credential(client, "aws_role", {"role_arn": ROLE})
    setup = (await client.get("/api/functions/aws/setup", params={"credential_id": cid})).json()
    assert setup["quick_create_url"] is None
    assert "AWS::IAM::Role" in setup["template_body"]


async def test_a_role_connection_saves_before_the_role_exists(client: httpx.AsyncClient) -> None:
    """The role's trust policy needs the External ID, which only exists once the
    connection is saved — so saving cannot require the role's ARN."""
    cid = await _credential(client, "aws_role", {"region": "ap-southeast-2"})
    setup = (await client.get("/api/functions/aws/setup", params={"credential_id": cid})).json()
    assert setup["external_id"].startswith("tamtree-")


async def test_setup_is_only_for_aws_role_connections(client: httpx.AsyncClient) -> None:
    cid = await _credential(client, "https_function", {"url": "https://fn.example.com"})
    response = await client.get("/api/functions/aws/setup", params={"credential_id": cid})
    assert response.status_code == 422


# -- the template and the connection test --------------------------------------


def test_the_template_trusts_only_the_principal_with_the_external_id() -> None:
    template = yaml.safe_load(functions_api.role_template())
    role = template["Resources"]["TamtreeFunctionsRole"]["Properties"]
    (statement,) = role["AssumeRolePolicyDocument"]["Statement"]
    assert statement["Principal"] == {"AWS": {"Ref": "TamtreePrincipalArn"}}
    assert statement["Condition"] == {"StringEquals": {"sts:ExternalId": {"Ref": "ExternalId"}}}
    # Named by parameter, not after the stack (the manual F1 run's surprise).
    assert role["RoleName"] == {"Ref": "RoleName"}
    actions = {
        action
        for policy in role["Policies"]
        for stmt in policy["PolicyDocument"]["Statement"]
        for action in ([stmt["Action"]] if isinstance(stmt["Action"], str) else stmt["Action"])
    }
    # Call and list — nothing that writes, and no iam:* at all.
    assert actions == {
        "lambda:ListFunctions",
        "lambda:InvokeFunction",
        "lambda:GetFunctionConfiguration",
        "lambda:GetFunctionEventInvokeConfig",
    }


async def test_an_aws_role_connection_test_runs_the_trust_probe(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    probed: list[dict[str, str]] = []

    async def probe(**kwargs: str) -> tuple[bool, str]:
        probed.append(kwargs)
        return False, "lets Tamtree in without an External ID"

    monkeypatch.setattr("tamtree_nodes.functions.aws_identity.probe_role", probe)
    cid = await _credential(client, "aws_role", {"role_arn": ROLE, "region": "eu-west-1"})
    result = (await client.post(f"/api/credentials/{cid}/test", headers=CSRF)).json()
    assert result["ok"] is False
    assert "without an External ID" in result["message"]
    assert probed[0]["role_arn"] == ROLE
    assert probed[0]["region"] == "eu-west-1"
    assert probed[0]["external_id"].startswith("tamtree-")
