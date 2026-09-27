"""`GrpcWorkspaceRuntime` through `ToolRuntimeContract`, against the shipped agent image.

`test_grpc_workspace_runtime.py` holds the driver to the contract against a fake
agent. This holds it against the real one: the `tamtree-runtime` image, started
here, dialled through the driver the engine workers use. It lives on this side
of the repo line since D17 — the runtime repo installs nothing of the product
but `tamtree-exec`, so it can no longer import this client — and the runtime
repo keeps its own wire-level suite for what the agent alone promises.

**Run it with `make conformance`.** An ordinary test run skips it, because it
needs Docker and an image. `make conformance` sets `TAMTREE_CONFORMANCE_IMAGE`,
and from then on nothing skips: a missing image *fails*, and so does a stale
one. That difference is the point — a conformance job that goes green by
skipping is how a broken wire ships (it happened once, in the thirteenth
external-runtime session).

*Stale* is concrete: the image's installed `tamtree-exec` must be the version
this checkout builds. Otherwise the parity cells below compare two different
executors and prove nothing about either.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import tomllib
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from tamtree_exec.code_execution import ExecLimits, run_code
from tamtree_kernel.workspace_runtime import GrpcWorkspaceRuntime, StaticEndpointResolver
from tamtree_plugin_sdk import ToolLimits, ToolSpec
from tamtree_plugin_sdk.testing import ToolRuntimeContract

IMAGE = os.environ.get("TAMTREE_CONFORMANCE_IMAGE", "")
WORKSPACE = "ws_a"  # the id `ToolRuntimeContract` sends
_ROOT = Path(__file__).resolve().parents[4]

pytestmark = pytest.mark.skipif(
    not IMAGE, reason="needs the App Runtime image — run `make conformance`"
)


def _exec_version_here() -> str:
    project = tomllib.loads((_ROOT / "packages/exec/pyproject.toml").read_text())["project"]
    version = project["version"]
    assert isinstance(version, str)
    return version


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=False)


def _wait_for_serving(address: str, *, deadline_s: float = 30.0) -> None:
    import grpc
    import tamtree_runtime_proto as rt

    started, last = time.monotonic(), None
    while time.monotonic() - started < deadline_s:
        try:
            with grpc.insecure_channel(address) as channel:
                reply = channel.unary_unary(
                    "/tamtree.runtime.v1.RuntimeService/Health",
                    request_serializer=rt.HealthRequest.SerializeToString,
                    response_deserializer=rt.HealthResponse.FromString,
                )(rt.HealthRequest(), timeout=2.0)
            if reply.status == rt.ServingStatus.SERVING_STATUS_SERVING:
                return
        except Exception as error:  # not up yet is the normal case
            last = error
            time.sleep(0.05)
    pytest.fail(f"{IMAGE} never reported SERVING within {deadline_s:.0f}s: {last}")


@pytest.fixture(scope="module")
def container() -> Iterator[str]:
    """The image, checked and running. Every refusal here is `pytest.fail`,
    never a skip: this fixture only runs when someone asked for conformance."""
    if shutil.which("docker") is None:
        pytest.fail("conformance was requested but docker is not on PATH")
    if _docker("image", "inspect", IMAGE).returncode != 0:
        pytest.fail(f"conformance was requested but {IMAGE} does not exist — build or pull it")
    probe = _docker(
        "run", "--rm", "--entrypoint", "python", IMAGE,
        "-c", "import importlib.metadata as m; print(m.version('tamtree-exec'))",
    )  # fmt: skip
    in_image, here = probe.stdout.strip(), _exec_version_here()
    if in_image != here:
        pytest.fail(
            f"{IMAGE} runs tamtree-exec {in_image or '(none)'}, this checkout builds {here}: "
            "the image is stale, and parity against it would compare two executors"
        )

    name = f"tamtree-conformance-{uuid.uuid4().hex[:8]}"
    started = _docker(
        "run", "--rm", "-d", "--name", name, "-p", "127.0.0.1::50051",
        "-e", f"TAMTREE_RUNTIME_WORKSPACE_ID={WORKSPACE}", IMAGE,
    )  # fmt: skip
    if started.returncode != 0:
        pytest.fail(f"{IMAGE} would not start: {started.stderr.strip()}")
    try:
        address = _docker("port", name, "50051/tcp").stdout.strip().splitlines()[0].strip()
        _wait_for_serving(address)
        yield address
    finally:
        _docker("rm", "-f", name)


def _code_tool(*, side_effecting: bool = False) -> ToolSpec:
    return ToolSpec(id="tool_code", kind="code", side_effecting=side_effecting, entrypoint="code")


class TestTheShippedAgentThroughTheClient(ToolRuntimeContract):
    """The contract, unchanged, with the product's client on one end and the
    shipped agent on the other — refusal without an idempotency key, dedup on
    replay, `binary_store` accepted."""

    address: str

    @pytest.fixture(autouse=True)
    def _address(self, container: str) -> None:
        self.address = container

    def make_runtime(self) -> GrpcWorkspaceRuntime:
        return GrpcWorkspaceRuntime(StaticEndpointResolver(self.address))

    def make_tool(self, *, side_effecting: bool = False) -> ToolSpec:
        return _code_tool(side_effecting=side_effecting)


PARITY_CASES = {
    "arithmetic": "items = [{'json': {'n': item['json']['n'] + 1}} for item in items]",
    "stdout": "print('hello from the pod')\nitems = [{'json': {'ok': True}}]",
    "large-int": "items = [{'json': {'n': 9007199254740993}}]",
    "failure": "items = [{'json': {'x': inputs['missing']}}]",
}


@pytest.mark.parametrize("case", sorted(PARITY_CASES))
async def test_the_client_and_the_image_agree_with_run_code(container: str, case: str) -> None:
    """The same step, both drivers, one answer — through the real client."""
    code, items = PARITY_CASES[case], [{"json": {"n": 1}}, {"json": {"n": 2}}]
    direct = await run_code(
        code=code, language="python", items=items, limits=ExecLimits(timeout_s=30)
    )
    through: Any = await GrpcWorkspaceRuntime(StaticEndpointResolver(container)).execute(
        _code_tool(),
        {"code": code, "language": "python", "items": items},
        workspace_id=WORKSPACE,
        idempotency_key=None,
        limits=ToolLimits(timeout_s=30),
    )
    if direct.ok:
        assert through.ok, through.error
        assert json.dumps(through.output["items"]) == json.dumps(direct.items)
        assert through.output["logs"] == direct.logs
    else:
        assert through.ok is False and through.error == direct.error
