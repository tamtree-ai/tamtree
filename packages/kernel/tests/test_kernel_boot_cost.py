"""§20.1: importing the kernel must not drag the App Runtime client in with it.

`GrpcWorkspaceRuntime` lives in this package but its dependencies do not: they
are the `runtime-client` extra, imported lazily inside the methods that dial
(D16, §17.6). Every deployment pays the cost of `import tamtree_kernel`; only the
ones that select the driver should pay for gRPC.

This was true before and untested, because it was enforced by an accident —
`grpcio` was not installed anywhere, so a stray top-level import would have
failed loudly. Since 2026-08-31 the root project requests
`tamtree-kernel[runtime-client]`, so grpcio *is* installed, the accident is gone,
and a top-level `import grpc` would now sail through every suite in the repo.
Hence a test that says what the accident used to say.
"""

import subprocess
import sys


def _modules_after(statement: str) -> set[str]:
    """Import in a fresh interpreter — this process has already imported half
    the world, so `sys.modules` here answers a different question."""
    probe = (
        f"{statement}\n"
        "import sys, json\n"
        "print(json.dumps(sorted(m for m in sys.modules if m.split('.')[0] in "
        "{'grpc', 'grpc_tools', 'tamtree_runtime_proto'})))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    import json

    return set(json.loads(result.stdout))


def test_importing_the_kernel_does_not_import_grpc() -> None:
    assert _modules_after("import tamtree_kernel") == set()


def test_importing_the_driver_module_does_not_import_grpc_either() -> None:
    """Even naming the module is free. `build_tool_runtime()` imports it to
    decide, and a deployment that decides *against* the driver has then paid
    nothing — which is the whole reason the imports are inside the methods
    rather than at the top of the file.
    """
    assert _modules_after("import tamtree_kernel.workspace_runtime") == set()
