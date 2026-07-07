"""P4.8 worker-side skill source: the harness `SkillStore` seam backed by
`skill_versions` (WS3, D6). The worker resolves the pinned
`skill_version_id`s from the Agent root node params at graph build; the
harness refuses anything whose `scan_status` is not `clean`."""

from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = ["PostgresSkillResolver"]


class PostgresSkillResolver:
    def __init__(self, db: AsyncEngine) -> None:
        self._db = db

    async def resolve_skills(
        self, workspace_id: str, skill_version_ids: list[str]
    ) -> list[dict[str, Any]]:
        if not skill_version_ids:
            return []
        async with self._db.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            rows = (
                await conn.execute(
                    text(
                        "SELECT v.id, s.name, v.content_md, v.scan_status"
                        " FROM skill_versions v"
                        " JOIN skills s ON s.id = v.skill_id"
                        " WHERE v.id = ANY(CAST(:ids AS uuid[]))"
                    ),
                    {"ids": skill_version_ids},
                )
            ).all()
        return [
            {
                "id": str(row.id),
                "name": row.name,
                "content_md": row.content_md,
                "scan_status": row.scan_status,
            }
            for row in rows
        ]
