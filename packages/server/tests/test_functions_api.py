"""§17.13 the Cloud Function step's studio lookups: the function picker and the
AWS setup screen — plus the role template they hand out, and the `aws_role`
connection test."""

import re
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
from tamtree_server import credential_setup_aws, functions_api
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


async def test_bedrock_setup_names_its_own_role_and_switches_lambda_off(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_AWS_PRINCIPAL_ARN", "arn:aws:iam::999999999999:role/tamtree")
    monkeypatch.setenv("TAMTREE_AWS_TEMPLATE_URL", "https://s3.amazonaws.com/b/role.yaml")
    cid = await _credential(client, "aws_role", {"role_arn": ROLE})
    response = await client.get(f"/api/credentials/{cid}/aws-setup", params={"purpose": "bedrock"})
    assert response.status_code == 200, response.text
    setup = response.json()
    # Still `tamtree-*`, so the worker's AssumeRole policy matches it, but not
    # the Cloud Functions role's name: one connection may need both.
    name = f"tamtree-bedrock-{setup['external_id'].removeprefix('tamtree-')[:8]}"
    assert f"stackName={name}" in setup["quick_create_url"]
    assert f"param_RoleName={name}" in setup["quick_create_url"]
    assert "param_BedrockModels=%2A" in setup["quick_create_url"]
    assert "param_LambdaFunctions=false" in setup["quick_create_url"]
    assert f"RoleName={name}" in setup["cli_command"]
    # Quoted, or a shell globs the `*`.
    assert "'BedrockModels=*'" in setup["cli_command"]
    assert "'LambdaFunctions=false'" in setup["cli_command"]


async def test_functions_setup_under_the_credential_matches_the_old_route(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAMTREE_AWS_PRINCIPAL_ARN", "arn:aws:iam::999999999999:role/tamtree")
    monkeypatch.setenv("TAMTREE_AWS_TEMPLATE_URL", "https://s3.amazonaws.com/b/role.yaml")
    cid = await _credential(client, "aws_role", {"role_arn": ROLE})
    new = await client.get(f"/api/credentials/{cid}/aws-setup", params={"purpose": "functions"})
    old = await client.get("/api/functions/aws/setup", params={"credential_id": cid})
    assert new.status_code == old.status_code == 200
    assert new.json() == old.json()
    # The template's defaults are the Cloud Functions role: nothing to override.
    assert "BedrockModels" not in new.json()["cli_command"]
    assert "BedrockModels" not in new.json()["quick_create_url"]


async def test_both_is_the_cloud_functions_stack_with_bedrock_added(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One connection holds one role ARN, so a connection used for both is one
    role — under the Cloud Functions stack's name, so deploying updates it."""
    monkeypatch.setenv("TAMTREE_AWS_PRINCIPAL_ARN", "arn:aws:iam::999999999999:role/tamtree")
    monkeypatch.setenv("TAMTREE_AWS_TEMPLATE_URL", "https://s3.amazonaws.com/b/role.yaml")
    cid = await _credential(client, "aws_role", {"role_arn": ROLE})
    both = (
        await client.get(f"/api/credentials/{cid}/aws-setup", params={"purpose": "both"})
    ).json()
    functions = (
        await client.get(f"/api/credentials/{cid}/aws-setup", params={"purpose": "functions"})
    ).json()
    name = f"tamtree-functions-{both['external_id'].removeprefix('tamtree-')[:8]}"
    assert f"--stack-name {name} " in both["cli_command"]
    assert f"--stack-name {name} " in functions["cli_command"]
    assert "'BedrockModels=*'" in both["cli_command"]
    assert "LambdaFunctions" not in both["cli_command"]  # left at its default, on
    assert "param_BedrockModels=%2A" in both["quick_create_url"]


@pytest.mark.parametrize("params", [{}, {"purpose": "s3"}])
async def test_setup_needs_a_known_purpose(
    client: httpx.AsyncClient, params: dict[str, str]
) -> None:
    cid = await _credential(client, "aws_role", {"role_arn": ROLE})
    response = await client.get(f"/api/credentials/{cid}/aws-setup", params=params)
    assert response.status_code == 422


async def test_setup_is_only_for_aws_role_connections(client: httpx.AsyncClient) -> None:
    cid = await _credential(client, "https_function", {"url": "https://fn.example.com"})
    response = await client.get("/api/functions/aws/setup", params={"credential_id": cid})
    assert response.status_code == 422


# -- the template and the connection test --------------------------------------


def _template() -> dict[str, Any]:
    return yaml.safe_load(credential_setup_aws.role_template())  # type: ignore[no-any-return]


def _conditional_policies(role: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Each inline policy is `Fn::If: [condition, policy, AWS::NoValue]`."""
    policies = {}
    for entry in role["Policies"]:
        condition, policy, absent = entry["Fn::If"]
        assert absent == {"Ref": "AWS::NoValue"}
        policies[condition] = policy
    return policies


def _actions(policy: dict[str, Any]) -> set[str]:
    return {
        action
        for stmt in policy["PolicyDocument"]["Statement"]
        for action in ([stmt["Action"]] if isinstance(stmt["Action"], str) else stmt["Action"])
    }


def test_the_template_trusts_only_the_principal_with_the_external_id() -> None:
    role = _template()["Resources"]["TamtreeFunctionsRole"]["Properties"]
    (statement,) = role["AssumeRolePolicyDocument"]["Statement"]
    assert statement["Principal"] == {"AWS": {"Ref": "TamtreePrincipalArn"}}
    assert statement["Condition"] == {"StringEquals": {"sts:ExternalId": {"Ref": "ExternalId"}}}
    # Named by parameter, not after the stack (the manual F1 run's surprise).
    assert role["RoleName"] == {"Ref": "RoleName"}


def test_the_template_grants_only_calls_and_lists() -> None:
    role = _template()["Resources"]["TamtreeFunctionsRole"]["Properties"]
    policies = _conditional_policies(role)
    assert set(policies) == {"AllowLambda", "AllowBedrock"}
    # Call and list — nothing that writes, no iam:*, no aws-marketplace:*.
    assert _actions(policies["AllowLambda"]) == {
        "lambda:ListFunctions",
        "lambda:InvokeFunction",
        "lambda:GetFunctionConfiguration",
        "lambda:GetFunctionEventInvokeConfig",
    }
    assert _actions(policies["AllowBedrock"]) == {
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream",
        "bedrock:Rerank",
    }
    (invoke,) = [
        stmt
        for stmt in policies["AllowBedrock"]["PolicyDocument"]["Statement"]
        if stmt["Sid"] == "InvokeModels"
    ]
    assert {"Fn::Sub": "arn:${AWS::Partition}:bedrock:*::foundation-model/${BedrockModels}"} in (
        invoke["Resource"]
    )


def test_the_template_defaults_are_the_cloud_functions_role() -> None:
    """Updating an existing Cloud Functions stack without new values must not
    change its role: Lambda stays on and Bedrock stays off."""
    template = _template()
    params = template["Parameters"]
    assert params["LambdaFunctions"]["Default"] == "true"
    assert params["BedrockModels"]["Default"] == ""
    lambda_policy = _conditional_policies(
        template["Resources"]["TamtreeFunctionsRole"]["Properties"]
    )["AllowLambda"]
    assert lambda_policy["PolicyName"] == "tamtree-cloud-functions"
    description = template["Resources"]["TamtreeFunctionsRole"]["Properties"]["Description"]
    assert description["Fn::If"][0] == "AllowBedrock"
    assert description["Fn::If"][2] == (
        "Assumed by Tamtree to call Lambda functions for Cloud Function steps."
    )


@pytest.mark.parametrize(
    ("value", "allowed"),
    [
        ("", True),
        ("*", True),
        ("anthropic.*", True),
        ("amazon.titan-embed-text-v2:0", True),
        ("anthropic.*.v2", False),
        ("anthropic claude", False),
    ],
)
def test_bedrock_models_takes_all_a_prefix_or_none(value: str, allowed: bool) -> None:
    pattern = _template()["Parameters"]["BedrockModels"]["AllowedPattern"]
    assert (re.fullmatch(pattern, value) is not None) is allowed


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
