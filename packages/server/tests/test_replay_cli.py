"""DP-C/C4 — `tamtree replay <run> --from <step>`: re-run a run from one node.
Hermetic: the replay POST → poll (or `--watch` stream) is driven over
`httpx.MockTransport`; no live worker, no real waiting.
"""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from tamtree_server.cli import main

_RUN = "0192a000-0000-7000-8000-0000000000c1"
_NEW = "0192a000-0000-7000-8000-0000000000c2"


@pytest.fixture
def ctx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("TAMTREE_CONTEXT_KEYRING", "off")
    monkeypatch.delenv("TAMTREE_API_KEY", raising=False)
    main(["login", "http://t.test", "--key", "ttk_w", "--context", "dev"])


def _install(monkeypatch: pytest.MonkeyPatch, handler: "Any") -> None:
    transport = httpx.MockTransport(handler)
    real = httpx.Client

    def factory(*args: object, **kwargs: object) -> httpx.Client:
        kwargs.pop("transport", None)
        return real(*args, transport=transport, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "Client", factory)
    monkeypatch.setattr("time.sleep", lambda _: None)


def test_cli_replay_polls_to_success(
    ctx: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            assert request.url.path == f"/v1/runs/{_RUN}/replay"
            seen["body"] = json.loads(request.content)
            return httpx.Response(202, json={"run": {"id": _NEW, "status": "queued"}})
        assert request.url.path == f"/v1/runs/{_NEW}"
        return httpx.Response(200, json={"id": _NEW, "status": "succeeded"})

    _install(monkeypatch, handler)
    rc = main(["replay", _RUN, "--from", "greet", "--context", "dev"])
    assert rc == 0
    assert seen["body"] == {"from_step": "greet"}
    out = capsys.readouterr().out
    assert f"replay run {_NEW} started from step 'greet'" in out


def test_cli_replay_failed_run_nonzero(ctx: None, monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(202, json={"run": {"id": _NEW, "status": "queued"}})
        return httpx.Response(
            200, json={"id": _NEW, "status": "failed", "error": {"message": "boom"}}
        )

    _install(monkeypatch, handler)
    assert main(["replay", _RUN, "--from", "greet", "--context", "dev"]) == 1


def test_cli_replay_watch_streams(
    ctx: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    body = b"".join(
        f"event: {n}\ndata: {json.dumps(d)}\n\n".encode()
        for n, d in [("run_complete", {"status": "succeeded", "total_cost_usd": 0.0})]
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(202, json={"run": {"id": _NEW, "status": "queued"}})
        assert request.url.path == f"/v1/runs/{_NEW}/stream"
        return httpx.Response(200, content=body)

    _install(monkeypatch, handler)
    rc = main(["replay", _RUN, "--from", "greet", "--watch", "--context", "dev"])
    assert rc == 0
    assert "run succeeded" in capsys.readouterr().out


def test_cli_replay_surfaces_422(ctx: None, monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            422,
            json={"error": {"code": "validation_error", "message": "step 'x' is not in this flow"}},
        )

    _install(monkeypatch, handler)
    assert main(["replay", _RUN, "--from", "x", "--context", "dev"]) == 1
