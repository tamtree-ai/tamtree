"""R4 (architecture review F4): a transaction learns its tenant in one place.

RLS reads `app.workspace_id`, and every transaction used to set it with its own
copy of the statement (35 private `_tx` helpers, ~150 inline copies). Now
`tamtree_server.db.tenant` holds it: `tenant_tx`, `set_tenant` and
`set_app_setting`. This test fails if `set_config('app.` is written anywhere
else in `tamtree_server`, so the next thing a transaction must carry (the ACL
user, a statement timeout) is a one-file change.

Migrations are exempt: they run synchronously, once, against a fixed schema,
and must not import runtime code that later releases change.
"""

import re
from pathlib import Path

import pytest
import tamtree_server
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.db.tenant import APP_SETTINGS, set_app_setting, tenant_tx

SERVER = Path(tamtree_server.__file__).parent
_SET_CONFIG = re.compile(r"set_config\(\s*'app\.")
_HOME = {"db"}
_EXEMPT = {"migrations"}


def _offenders() -> list[str]:
    hits = []
    for path in sorted(SERVER.rglob("*.py")):
        top = path.relative_to(SERVER).parts[0]
        if top in _HOME or top in _EXEMPT:
            continue
        for lineno, line in enumerate(path.read_text().splitlines(), 1):
            if _SET_CONFIG.search(line):
                hits.append(f"{path.relative_to(SERVER)}:{lineno}")
    return hits


def test_set_config_app_lives_only_in_db() -> None:
    offenders = _offenders()
    assert not offenders, (
        "set `app.*` through `tamtree_server.db.tenant` (tenant_tx / set_tenant / "
        "set_app_setting), not inline:\n  " + "\n  ".join(offenders)
    )


def test_no_private_tenant_transaction_helper_is_defined() -> None:
    """The copies were all named `_tx`, `_tenant` or `_scoped_tx` and built on
    `asynccontextmanager`. An alias import is fine; a new body is not."""
    pattern = re.compile(
        r"@asynccontextmanager\s+async def (_tx|_tenant|_scoped_tx|_tenant_tx)\(", re.MULTILINE
    )
    found = [
        f"{p.relative_to(SERVER)}: {m.group(1)}"
        for p in sorted(SERVER.rglob("*.py"))
        if p.relative_to(SERVER).parts[0] not in _EXEMPT
        for m in pattern.finditer(p.read_text())
    ]
    assert not found, "import `tenant_tx` / `workspace_tx` instead:\n  " + "\n  ".join(found)


async def test_set_app_setting_refuses_a_name_no_policy_reads() -> None:
    with pytest.raises(ValueError, match=r"app\.workspace"):
        await set_app_setting(None, "workspace", "x")  # type: ignore[arg-type]
    assert "workspace_id" in APP_SETTINGS


async def test_tenant_tx_scopes_the_transaction_and_then_forgets(
    app_engine: AsyncEngine,
) -> None:
    """The setting is transaction-local: it is visible inside, and a pooled
    connection does not carry it into the next transaction."""
    from sqlalchemy import text

    async with tenant_tx(app_engine, "ws-r4", user_id="u-r4") as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT current_setting('app.workspace_id', true),"
                    " current_setting('app.user_id', true)"
                )
            )
        ).one()
        assert tuple(row) == ("ws-r4", "u-r4")
    async with app_engine.begin() as conn:
        after = (
            await conn.execute(text("SELECT current_setting('app.workspace_id', true)"))
        ).scalar()
        assert after in (None, "")
