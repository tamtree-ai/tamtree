"""The `topic-to-video` showcase's loop, actually executed.

The worked example in `examples/packages/topic-to-video/` was shipped validated
but never *run*: `test_topic_to_video_example_reference.py` puts the shipped
YAML through `validate_flow` and the real expression evaluator, which catches a
bad param or a typo'd subscript, and stops exactly where execution begins. The
live run it defers to needs a chat model profile and a funded image-API key, so
it stays a human walkthrough in the package README.

This is the middle option: a **real Temporal workflow** running the **shipped
body flow** over a **local fixture image API**, so the loop executes for real
and costs nothing. What that buys is the four claims the package makes about
flow 2 that no static check can reach:

1. the Loop runs the body once per scene, each pass making its own vendor call;
2. the generated image crosses the loop boundary back to the parent as a binary
   attachment — the README's "no Asset Library round-trip is needed to *cross*
   the boundary";
3. `label_image` puts the scene title back on the item, so the parent's
   `{{ $json['title'] }}` resolves;
4. `on_item_error: skip` lands one bad scene on `failed` and still ships the
   rest — **with the surviving titles still on the right images**, which is the
   whole reason flow 2 does not use flow 1's `$node('split_scenes').items[$item]`
   recipe.

Claim 4 is the one worth the machinery. Under `skip`, a dropped scene shifts
every later index, so flow 1's recipe would silently mislabel every image after
the failure — the failure mode is a *plausible-looking wrong answer*, not an
error, and only running it proves the design avoids it.

**What is shipped verbatim and what is not.** The body flow is loaded from
`generate-one-scene.yaml` with exactly one substitution: its two vendor URLs are
redirected at the fixture (there is no self-hostable stand-in for an image
model — `gaps.md` #6). Its credential wiring, expressions, node graph and step
settings are untouched. The parent takes its `split_out` and `tamtree.loop`
params verbatim from `topic-to-video-loop.yaml`, and substitutes the head
(`manual_trigger → extract`, which needs a chat model) and the tail
(`save_asset → media`, which needs the Asset Library and ffmpeg) — neither is
loop machinery, and both are covered elsewhere.
"""

from collections.abc import AsyncIterator, Iterator
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock, Thread
from typing import Any, ClassVar

import pytest
import yaml
from tamtree_engine import (
    TQ_DEFAULT,
    EngineSettings,
    InMemoryFlowProvider,
    InMemoryObjectStore,
    ObjectStore,
    PipelineWorkflow,
    RunInput,
    RuntimeContext,
    StepRecord,
    UsageTotals,
    step_output_key,
)
from tamtree_engine.lifecycle import RunLifecycleStatus, validate_transition
from tamtree_engine.temporal import create_worker
from tamtree_kernel import FlowDefinition, PluginRegistry
from tamtree_nodes.data import SplitOutNode
from tamtree_nodes.http import HttpRequestNode
from tamtree_nodes.utility import LoopNode, SetNode, SubworkflowTriggerNode
from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.groups import GROUP_CREDENTIAL_PROVIDERS, GROUP_NODES
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment

from .poll_store_stubs import PollStoreStubs

REPO_ROOT = Path(__file__).resolve().parents[3]
FLOWS = REPO_ROOT / "examples" / "packages" / "topic-to-video" / "template" / "flows"

#: The credential the shipped body binds as `api_key: fal_ai`. `api_key` with no
#: `header_name` sends `Authorization: <key>` — see `credential_auth_headers`.
API_KEY = "fixture-key-8fd21"

#: A one-pixel PNG. The bytes only have to survive the round trip intact.
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d494844520000000100000001080600000"
    "01f15c4890000000a49444154789c6360000002000100ffff03000006"
    "00057dd8b1a20000000049454e44ae426082"
)

#: The scene whose image generation the fixture refuses, standing in for a
#: vendor 500 on one prompt out of five. It is deliberately *not* the last
#: scene: a skip at the end shifts nothing, so it would prove nothing.
POISON_TITLE = "The middle scene"

SCENES = [
    {"scene_number": 1, "title": "Rain returns to the sea", "visual_prompt": "a grey storm"},
    {"scene_number": 2, "title": "A harbour wakes", "visual_prompt": "boats at dawn"},
    {"scene_number": 3, "title": POISON_TITLE, "visual_prompt": "the poison prompt"},
    {"scene_number": 4, "title": "Nets come up full", "visual_prompt": "a heavy catch"},
    {"scene_number": 5, "title": "The light goes out", "visual_prompt": "a dark lighthouse"},
]


# -- the fixture vendor -----------------------------------------------------


class VendorState:
    """What the fixture API was asked for, so the test can assert on traffic
    rather than only on the flow's output."""

    def __init__(self) -> None:
        self._lock = Lock()
        self.prompts: list[str] = []
        self.auth_headers: list[str | None] = []
        self.image_fetches: list[str] = []
        self.refuse_prompt: str | None = None
        # Set once the socket is bound. The handler cannot build its image URLs
        # from the request's `Host` header: `SafeHttpClient` pins the dial to the
        # resolved IP and rewrites `Host` to the bare hostname (SEC-C1), so the
        # port is not in it and the second hop would go to :80.
        self.base_url = ""

    def record_generate(self, prompt: str, auth: str | None) -> None:
        with self._lock:
            self.prompts.append(prompt)
            self.auth_headers.append(auth)

    def record_fetch(self, path: str) -> None:
        with self._lock:
            self.image_fetches.append(path)


@pytest.fixture
def vendor() -> Iterator[tuple[VendorState, str]]:
    """A stand-in for the image API: POST a prompt, get back a URL; GET the URL,
    get back the bytes. Two hops, because that is the shape the shipped body
    flow is built around (`generate_image` then `fetch_image`)."""
    state = VendorState()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:  # BaseHTTPRequestHandler's dispatch names
            length = int(self.headers.get("Content-Length", "0"))
            payload = yaml.safe_load(self.rfile.read(length).decode() or "{}")
            prompt = str(payload.get("prompt", ""))
            state.record_generate(prompt, self.headers.get("Authorization"))
            if prompt == state.refuse_prompt:
                self._send(500, b'{"detail":"model overloaded"}', "application/json")
                return
            url = f"{state.base_url}/image/{len(state.prompts)}.png"
            body = f'{{"images":[{{"url":"{url}"}}]}}'.encode()
            self._send(200, body, "application/json")

        def do_GET(self) -> None:
            state.record_fetch(self.path)
            self._send(200, PNG, "image/png")

        def log_message(self, *_: Any) -> None:  # silence the test server
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    address = server.server_address
    state.base_url = f"http://{address[0]!s}:{address[1]}"
    try:
        yield state, state.base_url
    finally:
        server.shutdown()
        server.server_close()


# -- doubles ----------------------------------------------------------------


class FixtureCredentials:
    """The `envelope` provider the HTTP node's `auth: credential` reads through.
    Real decryption is `packages/server`'s; what matters here is that the node
    fetches a key it never sees in the flow and puts it on the wire."""

    async def get(
        self, workspace_id: str, credential_id: str, *, run_id: str | None = None
    ) -> dict[str, str]:
        if credential_id != "fal_ai":
            raise KeyError(credential_id)
        return {"api_key": API_KEY}

    async def put(self, workspace_id: str, credential_id: str, data: dict[str, str]) -> None:
        return None

    async def delete(self, workspace_id: str, credential_id: str) -> None:
        return None


class RecordingRunStore(PollStoreStubs):
    """Records step rows, which is how pass execution is read back."""

    def __init__(self) -> None:
        self.status: RunLifecycleStatus = "queued"
        self.steps: list[StepRecord] = []

    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
        output_ref: str | None = None,
    ) -> None:
        if validate_transition(self.status, status):
            self.status = status

    async def record_step(self, record: StepRecord) -> None:
        self.steps.append(record)

    async def budget_exceeded(self, workspace_id: str) -> bool:
        return False

    async def usage_totals(self, workspace_id: str, run_id: str) -> UsageTotals:
        return UsageTotals(total_cost_usd=Decimal(0), tokens_in=0, tokens_out=0)

    async def clear_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str
    ) -> None:
        return None

    async def advance_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str, temporal: object
    ) -> str | None:
        # Nothing ever waits in this fake's queue: an advance clears the pointer.
        await self.clear_conversation(workspace_id, conversation_id, workflow_id=workflow_id)
        return None

    async def claim_queued_reply(
        self, workspace_id: str, conversation_id: str, *, run_id: str
    ) -> None:
        return None

    async def take_message(
        self, workspace_id: str, conversation_id: str, message_id: str, *, run_id: str
    ) -> None:
        return None

    async def deliver_message(
        self, workspace_id: str, conversation_id: str, message_id: str, *, run_id: str
    ) -> bool:
        return True

    async def create_triggered_run(
        self,
        workspace_id: str,
        flow_id: str,
        trigger_type: str,
        *,
        idempotency_key: str,
        trigger_id: str | None = None,
    ) -> None:
        return None

    async def create_error_run(
        self, workspace_id: str, flow_id: str, *, failed_run_id: str, idempotency_key: str
    ) -> None:
        return None


def _test_manifest(name: str) -> NodeManifest:
    return NodeManifest.model_validate(
        {
            "name": name,
            "display_name": name,
            "description": "test node",
            "category": "test",
            "kind": "action",
            "inputs": [{"name": "main"}],
            "outputs": [{"name": "main"}],
            "params": [],
        }
    )


class ScenesNode:
    """Stands in for `manual_trigger → tamtree.extract`, emitting one item in
    the shape Extract produces (`data.scenes`) so the real `split_out` beneath
    it is fed exactly what it is fed in the shipped flow."""

    manifest: ClassVar[NodeManifest] = _test_manifest("test.scenes")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": [Item.model_validate({"json": {"data": {"scenes": SCENES}}})]}


class ProbeNode:
    """Stands in for the `save_asset → media → save_asset` tail, capturing what
    the parent received on each of the loop's two output ports."""

    received: ClassVar[dict[str, list[Item]]] = {}
    manifest: ClassVar[NodeManifest] = _test_manifest("test.probe")

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ProbeNode.received[ctx.node_id] = ctx.input_items()
        return {"main": ctx.input_items()}


# -- the flows under test ---------------------------------------------------


def _shipped(name: str) -> dict[str, Any]:
    return dict(yaml.safe_load((FLOWS / f"{name}.yaml").read_text())["spec"])


def _shipped_params(name: str, node_id: str) -> dict[str, Any]:
    """One shipped node's params, so the test cannot drift from the package."""
    for node in _shipped(name)["nodes"]:
        if node["id"] == node_id:
            return dict(node.get("params") or {})
    raise AssertionError(f"{name}: no node {node_id!r}")


def _body_flow(vendor_url: str) -> FlowDefinition:
    """`generate-one-scene.yaml` as shipped, with its two vendor URLs redirected.

    Only the `url` params move. The credential binding, the `{{ }}` expressions
    (including `label_image`'s `$node('start').items[$item]`), the retry settings
    and the graph are the file's own.
    """
    spec = _shipped("generate-one-scene")
    redirected = 0
    for node in spec["nodes"]:
        if node["id"] == "generate_image":
            node["params"]["url"] = f"{vendor_url}/generate"
            redirected += 1
        elif node["id"] == "fetch_image":
            # Still an expression over the POST reply — the fixture returns a
            # URL of its own, so this stays the shipped `$json[...]` path.
            assert node["params"]["url"] == "{{ $json['body']['images'][0]['url'] }}"
            redirected += 1
    assert redirected == 2, "the shipped body no longer has the two vendor steps"
    return FlowDefinition.model_validate(spec)


def _parent_flow() -> FlowDefinition:
    """`split_scenes → per_scene → …` with both nodes' params taken from the
    shipped parent, so a change to the package's loop settings (batch size,
    error policy) is a change to what this test runs."""
    loop_params = _shipped_params("topic-to-video-loop", "per_scene") | {"flow_id": "flow-body"}
    assert loop_params["on_item_error"] == "skip"
    assert loop_params["batch_size"] == 1
    return FlowDefinition.model_validate(
        {
            "flow_type": "pipeline",
            "nodes": [
                {"id": "scenes", "type": "test.scenes", "position": (0.0, 0.0)},
                {
                    "id": "split_scenes",
                    "type": "tamtree.split_out",
                    "position": (1.0, 0.0),
                    "params": _shipped_params("topic-to-video-loop", "split_scenes"),
                },
                {
                    "id": "per_scene",
                    "type": "tamtree.loop",
                    "position": (2.0, 0.0),
                    "params": loop_params,
                },
                {
                    # The shipped tail's first step is `save_image`, whose only
                    # expression is `name: {{ $json['title'] }}`. Set Fields
                    # resolves the same expression against the same item, which
                    # is the part worth executing — the Asset Library is not.
                    "id": "name_image",
                    "type": "tamtree.set",
                    "position": (3.0, 0.0),
                    "params": {"fields": {"asset_name": "{{ $json['title'] }}"}},
                },
                {"id": "shipped", "type": "test.probe", "position": (4.0, 0.0)},
                {"id": "dropped", "type": "test.probe", "position": (3.0, 1.0)},
            ],
            "connections": [
                {"from_node": "scenes", "from_port": "main", "to_node": "split_scenes"},
                {"from_node": "split_scenes", "from_port": "main", "to_node": "per_scene"},
                {"from_node": "per_scene", "from_port": "main", "to_node": "name_image"},
                {"from_node": "name_image", "from_port": "main", "to_node": "shipped"},
                {"from_node": "per_scene", "from_port": "failed", "to_node": "dropped"},
            ],
            "nodes_in_order": [
                "scenes",
                "split_scenes",
                "per_scene",
                "name_image",
                "shipped",
                "dropped",
            ],
        }
    )


# -- harness ----------------------------------------------------------------


def _registry() -> PluginRegistry:
    registry = PluginRegistry()
    for impl in (
        ScenesNode(),
        ProbeNode(),
        SplitOutNode(),
        HttpRequestNode(),
        SetNode(),
        LoopNode(),
        SubworkflowTriggerNode(),
    ):
        registry.register(GROUP_NODES, impl.manifest.name, impl, plugin="test-plugin")
    registry.register(
        GROUP_CREDENTIAL_PROVIDERS, "envelope", FixtureCredentials(), plugin="test-plugin"
    )
    return registry


@pytest.fixture(scope="module")
async def env() -> AsyncIterator[WorkflowEnvironment]:
    environment = await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    )
    try:
        yield environment
    finally:
        await environment.shutdown()


@pytest.fixture
def client(env: WorkflowEnvironment) -> Client:
    return env.client


@pytest.fixture(autouse=True)
def _reset() -> Iterator[None]:
    ProbeNode.received.clear()
    yield


async def _run(
    client: Client, vendor_url: str, *, run_id: str
) -> tuple[Any, RecordingRunStore, ObjectStore]:
    runs = RecordingRunStore()
    store = InMemoryObjectStore()
    ctx = RuntimeContext(
        registry=_registry(),
        # `egress_block_private` defaults to False off-prod, which is what lets
        # the fixture live on 127.0.0.1 (SEC-C1 blocks it in production).
        settings=EngineSettings(),
        object_store=store,
        flows=InMemoryFlowProvider(
            {
                ("flow-parent", 1): _parent_flow(),
                ("flow-body", 1): _body_flow(vendor_url),
            }
        ),
        runs=runs,
    )
    run = RunInput(run_id=run_id, flow_id="flow-parent", flow_version=1, workspace_id="ws-1")
    async with create_worker(client, ctx, TQ_DEFAULT):
        output = await client.execute_workflow(
            PipelineWorkflow.run, run, id=f"wf-{run_id}", task_queue=TQ_DEFAULT
        )
    return output, runs, store


def _passes(runs: RecordingRunStore) -> list[str]:
    return sorted(
        {
            record.node_id.split(".")[0]
            for record in runs.steps
            if record.node_id.startswith("per_scene:")
        },
        key=lambda prefix: int(prefix.rsplit(":", 1)[1]),
    )


# -- the happy path ---------------------------------------------------------


async def test_the_loop_generates_one_image_per_scene(
    client: Client, vendor: tuple[VendorState, str]
) -> None:
    state, url = vendor
    output, runs, _ = await _run(client, url, run_id="t2v-ok")

    assert output.status == "succeeded"
    # Five scenes at `batch_size: 1` -> five passes of the shipped body.
    assert _passes(runs) == [f"per_scene:{k}" for k in range(5)]
    # Each pass made its own vendor call, in scene order, with the prompt the
    # scene carried — the Loop is running the body, not replaying one result.
    assert state.prompts == [scene["visual_prompt"] for scene in SCENES]
    assert len(state.image_fetches) == 5


async def test_the_saved_key_reaches_the_vendor_and_the_flow_never_holds_it(
    client: Client, vendor: tuple[VendorState, str]
) -> None:
    """T1.1 end to end: `auth: credential` is a promise that the key is on the
    wire and nowhere in the definition."""
    state, url = vendor
    await _run(client, url, run_id="t2v-auth")

    assert state.auth_headers == [API_KEY] * 5
    assert API_KEY not in (FLOWS / "generate-one-scene.yaml").read_text()


async def test_the_image_crosses_the_loop_boundary_as_bytes(
    client: Client, vendor: tuple[VendorState, str]
) -> None:
    """The README's claim that a pass hands the binary straight back, so no
    `save_asset → load_asset` hop is needed to *cross* the boundary."""
    _, url = vendor
    _, _, store = await _run(client, url, run_id="t2v-binary")

    items = ProbeNode.received["shipped"]
    assert len(items) == 5
    for item in items:
        assert item.binary is not None, "the pass's image did not reach the parent"
        ref = item.binary["image"]
        assert ref.mime_type == "image/png"
        # Not just a reference: the bytes are really in the store behind it.
        assert await store.get_bytes(ref.storage_key) == PNG


async def test_the_body_puts_the_title_back_for_the_parent_to_read(
    client: Client, vendor: tuple[VendorState, str]
) -> None:
    """`label_image` exists so the parent can read `{{ $json['title'] }}`
    directly. Without it the HTTP step's output would have dropped the field."""
    _, url = vendor
    await _run(client, url, run_id="t2v-title")

    items = ProbeNode.received["shipped"]
    assert [item.json_["title"] for item in items] == [scene["title"] for scene in SCENES]
    # And the parent's own expression over it resolved.
    assert [item.json_["asset_name"] for item in items] == [scene["title"] for scene in SCENES]


# -- the claim that needs a failure -----------------------------------------


async def test_a_refused_scene_is_skipped_and_the_rest_still_ship(
    client: Client, vendor: tuple[VendorState, str]
) -> None:
    state, url = vendor
    state.refuse_prompt = "the poison prompt"
    output, runs, _ = await _run(client, url, run_id="t2v-skip")

    # `on_item_error: skip` — the run succeeds, having lost one scene.
    assert output.status == "succeeded"
    # All five passes still ran: a skip drops an item, it does not stop the loop.
    assert _passes(runs) == [f"per_scene:{k}" for k in range(5)]

    survivors = ProbeNode.received["shipped"]
    assert len(survivors) == 4
    assert POISON_TITLE not in [item.json_["title"] for item in survivors]

    # The skipped scene is on `failed`, not silently gone — and it arrives as
    # the *input* the pass was given, with the vendor's complaint beside it, so
    # a recovery branch can retry exactly that scene.
    dropped = ProbeNode.received["dropped"]
    assert len(dropped) == 1
    assert [scene["title"] for scene in dropped[0].json_["items"]] == [POISON_TITLE]
    assert dropped[0].json_["iteration"] == 2  # the third scene, not the last
    assert dropped[0].json_["error"]


async def test_the_surviving_titles_still_match_their_own_images(
    client: Client, vendor: tuple[VendorState, str]
) -> None:
    """The bug flow 2 is shaped to avoid, and the only one here that a static
    check could never find.

    After a skip at scene 3, `$node('split_scenes').items[$item]` — flow 1's
    recipe — would give the parent's 3rd surviving item the 3rd *scene's* title,
    i.e. the title of the scene that failed, and shift every one after it. The
    output would look completely reasonable and be wrong. Flow 2 reads the title
    off the item the pass returned, so it cannot shift.
    """
    state, url = vendor
    state.refuse_prompt = "the poison prompt"
    _, _, store = await _run(client, url, run_id="t2v-align")

    survivors = ProbeNode.received["shipped"]
    expected = [scene["title"] for scene in SCENES if scene["title"] != POISON_TITLE]
    assert [item.json_["title"] for item in survivors] == expected
    # Pin the failure mode explicitly: index 2 must be scene 4's title, which is
    # what the shifted recipe would have got wrong.
    assert survivors[2].json_["title"] == "Nets come up full"

    # Each survivor still carries its own image, so a skip did not desynchronise
    # the binaries from the titles either.
    for item in survivors:
        assert item.binary is not None
        assert await store.get_bytes(item.binary["image"].storage_key) == PNG


async def test_the_whole_loop_is_still_one_step_in_the_timeline(
    client: Client, vendor: tuple[VendorState, str]
) -> None:
    """A 5-scene run must not put 5 rows in the run timeline — the passes are
    recorded beneath the loop's single step, which is what keeps a 25-scene run
    readable (the shipped flow allows `max_iterations: 25`)."""
    _, url = vendor
    _, runs, store = await _run(client, url, run_id="t2v-timeline")

    assert [record.node_id for record in runs.steps].count("per_scene") == 1
    doc = await store.get_json(step_output_key("ws-1", "t2v-timeline", "per_scene"))
    assert doc is not None and doc["failed"] == []
