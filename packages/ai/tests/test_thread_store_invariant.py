"""§19.4 invariant: raw `PostgresSaver` / `AsyncPostgresSaver` use is confined to
the thread-store carve-out. `TenantCheckpointer` (in `checkpointer.py`) is the ONLY
path any Tamtree code takes to conversation state — thread ids are tenant-derived
there, so a leaked/guessed `conversation_id` can never address another workspace's
thread. `worker.py` is the sanctioned boot wiring that constructs the pooled saver
and immediately wraps it in `TenantCheckpointer`.

A static guard, because import-linter is module-level and cannot forbid a single
symbol while allowing the rest of `langgraph.checkpoint.postgres`.
"""

from pathlib import Path

import tamtree_ai

# The two files allowed to name the raw saver: the wrapper and its boot wiring.
_ALLOWED = {"checkpointer.py", "worker.py"}


def test_postgres_saver_confined_to_the_checkpointer_carve_out() -> None:
    package_root = Path(tamtree_ai.__file__).parent
    offenders: list[str] = []
    for py in package_root.rglob("*.py"):
        if py.name in _ALLOWED:
            continue
        if "PostgresSaver" in py.read_text():
            offenders.append(str(py.relative_to(package_root)))
    assert not offenders, (
        "raw PostgresSaver used outside the thread-store carve-out "
        f"({sorted(_ALLOWED)}): {offenders}. Route all thread-store access "
        "through TenantCheckpointer (§19.4)."
    )
