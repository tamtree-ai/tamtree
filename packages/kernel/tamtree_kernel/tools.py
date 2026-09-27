"""The host's half of §17.6: how a caller reads a `ToolRuntime`'s signature.

The Protocol, its data types and its conformance base are plugin contract and
live in `tamtree_plugin_sdk.tools` (D17, C2). This is what every *caller* of
`ToolRuntime.execute` needs and no implementer does, so it stays in the kernel.
"""

import functools
import inspect


@functools.cache
def accepts_binary_store(runtime_type: type) -> bool:
    """Whether a ToolRuntime type's `execute` takes the P14 `binary_store`
    kwarg (contracts 1.2.0). A `**kwargs` catch-all counts. Falls back to
    True when the signature can't be read (C-level/builtin), matching the
    current contract. Cached per type — the shape never changes at runtime.

    Lives beside the protocol rather than in any one caller: `binary_store` is
    additive at load time but not at call time, so *every* caller of
    `ToolRuntime.execute` must ask before passing it — the crew harness's tool
    shim and the engine's `ctx.run_tool` both do."""
    execute = getattr(runtime_type, "execute", None)
    if execute is None:
        return True
    try:
        params = inspect.signature(execute).parameters
    except (ValueError, TypeError):
        return True
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return True
    return "binary_store" in params
