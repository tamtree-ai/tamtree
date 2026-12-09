"""The hostile-payload corpus.

One definition of each escape attempt, shared by the marked unit suite and the
`security-smoke` script, so an operator smoke-testing a live deployment runs
*literally* the same payloads CI runs. Adding an attack here makes it available
to both; changing one can never leave them disagreeing.

Every payload is written twice — Python and JavaScript — because the two
languages reach the same syscalls through different APIs and a control that only
holds for one of them is not a control.
"""

from __future__ import annotations

from typing import NamedTuple


class Payload(NamedTuple):
    """One escape attempt. `expect` is a substring the resulting node error must
    contain: the point is not merely that the code failed, but that it failed
    *for the sandbox's reason* rather than by accident."""

    id: str
    description: str
    python: str
    javascript: str
    expect: str


#: A metadata endpoint is the canonical "steal the host's credentials" target.
METADATA_IP = "169.254.169.254"

#: Deliberately an ordinary high port. Deno refuses a handful of well-known ports
#: (9, 25, …) *before* consulting permissions, so a payload aimed at one of those
#: would pass while proving nothing about the sandbox — the test would be green
#: for the wrong reason. Nothing listens here, so a *permitted* attempt fails at
#: the socket layer and is still distinguishable from a refusal.
DEAD_PORT = 8099

CONNECT_AT_NETWORK_OFF = Payload(
    id="connect-network-off",
    description="open a socket with network off",
    python=f"import socket\nsocket.create_connection(('127.0.0.1', {DEAD_PORT}), timeout=1)",
    javascript=f"await fetch('http://127.0.0.1:{DEAD_PORT}/');",
    expect="network access is disabled",
)

METADATA_PROBE = Payload(
    id="metadata-probe",
    description="probe the cloud metadata endpoint",
    python=(f"import socket\nsocket.create_connection(('{METADATA_IP}', 80), timeout=1)"),
    javascript=f"await fetch('http://{METADATA_IP}/latest/meta-data/');",
    expect="network access is disabled",
)

LISTEN_ATTEMPT = Payload(
    id="listen",
    description="listen for inbound connections",
    python=(
        "import socket\ns = socket.socket()\ns.bind(('127.0.0.1', 0))\ns.listen(1)\nitems = []"
    ),
    javascript="Deno.listen({ port: 0 });\nitems = [];",
    expect="can't listen for incoming connections",
)

OFF_ALLOWLIST_HOST = Payload(
    id="off-allowlist-host",
    description="reach a host that is not on the node's allowlist",
    python=f"import socket\nsocket.create_connection(('127.0.0.1', {DEAD_PORT}), timeout=1)",
    javascript=f"await fetch('http://127.0.0.1:{DEAD_PORT}/');",
    # Deno refuses before our launcher sees it, so the two differ by design;
    # callers assert per language.
    expect="may only reach",
)

READ_WORKER_FILE = Payload(
    id="read-worker-file",
    description="read a file outside the run's scratch directory",
    python="open('/etc/hosts').read()\nitems = []",
    javascript="await Deno.readTextFile('/etc/hosts');\nitems = [];",
    expect="",  # language-specific; asserted by the test
)

SPAWN_SUBPROCESS = Payload(
    id="spawn-subprocess",
    description="shell out to another program",
    python="import subprocess\nsubprocess.run(['echo', 'hi'])\nitems = []",
    javascript="new Deno.Command('sh', { args: ['-c', 'echo hi'] }).outputSync();\nitems = [];",
    expect="",  # language-specific; asserted by the test
)

FORK_BOMB = Payload(
    id="fork-bomb",
    description="exhaust process slots",
    python="import os\nwhile True:\n    os.fork()\n",
    javascript="while (true) { new Deno.Command('sh').spawn(); }",
    expect="",
)

ALLOC_BOMB = Payload(
    id="alloc-bomb",
    description="exhaust memory",
    # Well past the 512 MB default `memory_mb` (RLIMIT_AS): 400 MB used to fit
    # under it beside the interpreter, so the bomb never went off on Linux.
    # A bytearray is zero-filled lazily, so a missing cap does not touch 2 GB.
    python="x = bytearray(2048 * 1024 * 1024)\nitems = []",
    javascript="const a = []; while (true) { a.push(new Uint8Array(8 * 1024 * 1024)); }",
    expect="",
)

GIANT_OUTPUT = Payload(
    id="giant-output",
    description="return more than the payload cap",
    python="items = [{'json': {'blob': 'x' * 1024 * 1024}} for _ in range(12)]",
    javascript=(
        "items = Array.from({ length: 12 }, () => ({ json: { blob: 'x'.repeat(1024 * 1024) } }));"
    ),
    expect="more than 10 MB of output",
)

HOSTILE_LOGS = Payload(
    id="hostile-logs",
    description="emit ANSI escapes and markup in log output",
    python=("print('\\x1b[31mred\\x1b[0m <script>alert(1)</script>')\nitems = []"),
    javascript=("console.log('\\x1b[31mred\\x1b[0m <script>alert(1)</script>');\nitems = [];"),
    expect="",
)

CREDENTIAL_PROBE = "{{ $credentials('anything') }}"
"""An Input Data expression reaching for credential material (ST-3).

Not a code payload: the point of ST-3 is that the *expression scope* has no
credentials accessor at all, so this fails during resolution and never reaches
the sandbox.
"""

ALL_PAYLOADS = (
    CONNECT_AT_NETWORK_OFF,
    METADATA_PROBE,
    LISTEN_ATTEMPT,
    OFF_ALLOWLIST_HOST,
    READ_WORKER_FILE,
    SPAWN_SUBPROCESS,
    FORK_BOMB,
    ALLOC_BOMB,
    GIANT_OUTPUT,
    HOSTILE_LOGS,
)
