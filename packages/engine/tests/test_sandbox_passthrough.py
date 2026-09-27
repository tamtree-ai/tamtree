"""The workflow sandbox passes every Tamtree package through (D17 T0.3 R2).

A package missing from the passthrough list is re-imported per workflow run, so
a workflow sees a second `Item` class object and `isinstance` fails inside it,
or the worker refuses to boot. Nothing else notices, so the packages are named
here by import — the class a workflow actually uses — never by string.
"""

from tamtree_engine.temporal import _WORKFLOW_RUNNER
from tamtree_kernel.errors import TamtreeRunError
from tamtree_plugin_sdk import Item


def _root(cls: type) -> str:
    return cls.__module__.split(".", 1)[0]


def test_the_plugin_contract_passes_through() -> None:
    assert _root(Item) in _WORKFLOW_RUNNER.restrictions.passthrough_modules


def test_the_kernel_passes_through() -> None:
    assert _root(TamtreeRunError) in _WORKFLOW_RUNNER.restrictions.passthrough_modules
