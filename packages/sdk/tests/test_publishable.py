"""One decision, two files that have to agree about it.

`make wheels` builds what `PUBLIC_PACKAGES` names; `scripts/check_publish.py`
refuses anything not in `PUBLISHABLE`. If those two lists ever disagree, the
gate is either blocking a package we meant to publish or waving through one we
did not — and the second is the one with no undo. So they are checked against
each other here, where the suite runs, rather than trusted to stay in step.
"""

import importlib.util
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _gate_list() -> tuple[str, ...]:
    spec = importlib.util.spec_from_file_location(
        "_check_publish", _ROOT / "scripts" / "check_publish.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # `dataclasses` resolves a class's module through `sys.modules`, so a module
    # exec'd out of a path without being registered there cannot define one.
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        publishable = module.PUBLISHABLE
    finally:
        del sys.modules[spec.name]
    assert isinstance(publishable, tuple)
    return publishable


def _makefile_list() -> tuple[str, ...]:
    found = re.search(
        r"^PUBLIC_PACKAGES\s*=\s*(.+)$", (_ROOT / "Makefile").read_text(encoding="utf-8"), re.M
    )
    assert found is not None, "the Makefile no longer declares PUBLIC_PACKAGES"
    return tuple(found.group(1).split())


def test_the_makefile_builds_exactly_what_the_gate_allows() -> None:
    assert _makefile_list() == _gate_list()


def test_this_package_is_the_one_that_publishes() -> None:
    # Not a tautology: it is the assertion that catches a *third* package being
    # added to both lists at once, which is the shape the review would miss.
    assert _gate_list() == ("tamtree-sdk",)
