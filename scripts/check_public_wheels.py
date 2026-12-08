"""The public wheels stand alone, the way a stranger installs them.

The architecture says a plugin author needs `tamtree-plugin-sdk` and no monorepo checkout.
This makes that a test rather than a claim. In a fresh virtualenv that has never
seen this workspace it installs **only** the built public wheels (by path, so no
index can answer for their names), then:

1. imports every module of both packages and every name in their `__all__`;
2. asserts no kernel or application package is importable at all — not merely
   unimported, but absent, so nothing could have been leaning on it;
3. runs `examples/plugins/tamtree-guardrail-example`'s tests (its contract suite
   comes from `tamtree_plugin_sdk.testing`) against those wheels.

    make wheels && uv run --no-project python scripts/check_public_wheels.py

Exit 0 means the wheels stand alone.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "public"
EXAMPLE = ROOT / "examples" / "plugins" / "tamtree-guardrail-example"
# Everything a public wheel must never need. The kernel above all; the rest
# because any of them present would mean the venv is not a stranger's.
NOT_INSTALLED = (
    "tamtree_kernel",
    "tamtree_engine",
    "tamtree_server",
    "tamtree_ai",
    "tamtree_nodes",
    "tamtree_guardrails",
    "tamtree_evals",
    "tamtree_runner",
    "tamtree_authoring",
    "tamtree_testkit",
)

_PROBE = f"""
import importlib, importlib.util, pkgutil
checked = 0
for name in ("tamtree_plugin_sdk", "tamtree_exec"):
    package = importlib.import_module(name)
    modules = [package] + [
        importlib.import_module(info.name)
        for info in pkgutil.walk_packages(package.__path__, prefix=name + ".")
    ]
    for module in modules:
        for exported in getattr(module, "__all__", ()):
            getattr(module, exported)
            checked += 1
present = [m for m in {NOT_INSTALLED!r} if importlib.util.find_spec(m) is not None]
assert not present, f"not a stranger's venv: {{present}} importable"
print(f"surface: {{checked}} exported names resolve; no kernel or application package present")
"""


def _run(*cmd: str | Path, cwd: Path | None = None) -> None:
    shown = ("<probe>" if isinstance(c, str) and "\n" in c else str(c) for c in cmd)
    print("+", " ".join(shown), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def _wheel(prefix: str) -> Path:
    found = sorted(DIST.glob(f"{prefix}-*.whl"))
    if len(found) != 1:
        raise SystemExit(f"check-public-wheels: want one {prefix} wheel in {DIST}, found {found}")
    return found[0]


def main() -> int:
    plugin_sdk, exec_ = _wheel("tamtree_plugin_sdk"), _wheel("tamtree_exec")
    with tempfile.TemporaryDirectory(prefix="tamtree-public-wheels-") as tmp:
        venv = Path(tmp) / "venv"
        python = venv / "bin" / "python"
        _run("uv", "venv", "--quiet", "--python", "3.12", venv)
        # By path: the only way the names cannot be answered by an index.
        _run(
            "uv", "pip", "install", "--quiet", "--python", python,
            f"tamtree-plugin-sdk[testing] @ {plugin_sdk.as_uri()}",
            f"tamtree-exec @ {exec_.as_uri()}",
        )  # fmt: skip
        _run(python, "-c", _PROBE)
        # The example is what a third-party author copies. `--no-deps`: its only
        # dependency is the plugin SDK, which must come from the wheel above.
        _run("uv", "pip", "install", "--quiet", "--python", python, "--no-deps", EXAMPLE)
        _run(python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests", cwd=EXAMPLE)
    print("check-public-wheels: the public wheels stand alone.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
