"""The one number this package publishes under.

`tamtree-plugin-sdk` is versioned by `CONTRACTS_VERSION` and by nothing else: the
wheel metadata reads it out of `_version.py` (`[tool.hatch.version]`), and
`__version__` is the same constant. These assertions are what stops the two
from being allowed to drift back apart — a hand-written version in either
place fails here rather than at a release.
"""

import re
import tomllib
from pathlib import Path

from tamtree_plugin_sdk import CONTRACTS_VERSION, __version__

_PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def test_version_is_the_contract_version() -> None:
    assert __version__ == CONTRACTS_VERSION


def test_the_wheel_reads_the_same_constant() -> None:
    project = tomllib.loads(_PYPROJECT.read_text(encoding="utf-8"))
    assert "version" in project["project"]["dynamic"], (
        "a literal `version` in pyproject.toml is a second version line for this "
        "package; the wheel's version comes from CONTRACTS_VERSION"
    )
    source = project["tool"]["hatch"]["version"]
    assert source["path"] == "tamtree_plugin_sdk/_version.py"
    resolved = re.search(
        source["pattern"],
        (_PYPROJECT.parent / source["path"]).read_text(encoding="utf-8"),
    )
    assert resolved is not None, "hatch's version pattern no longer matches _version.py"
    assert resolved.group("version") == CONTRACTS_VERSION
