"""P4.8 SKILL.md format (WS3, D6): YAML frontmatter (`name`, `description`)
plus a markdown body — the prompt module composed at slot ④.

The full document (frontmatter included) is what `skill_versions.content_md`
stores; prompt assembly injects only the body. The frontmatter subset is
deliberately tiny — two scalar string fields — so it is parsed with a
strict line parser instead of a YAML dependency; unknown keys are ignored
for forward compatibility (Git-synced SKILL.md files may carry more).
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

__all__ = ["ParsedSkill", "SkillMarkdownError", "parse_skill_markdown"]

_DELIMITER = "---"
_KEY_VALUE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*)\s*:\s*(.*)$")


class SkillMarkdownError(ValueError):
    """The document is not a valid SKILL.md."""


class ParsedSkill(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    body: str = ""


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def parse_skill_markdown(content_md: str) -> ParsedSkill:
    """Parse one SKILL.md document. Raises `SkillMarkdownError` when the
    frontmatter block is missing/unterminated or `name` is absent."""
    lines = content_md.splitlines()
    if not lines or lines[0].strip() != _DELIMITER:
        raise SkillMarkdownError(
            "SKILL.md must start with a '---' frontmatter block declaring 'name'"
        )
    fields: dict[str, str] = {}
    body_start: int | None = None
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == _DELIMITER:
            body_start = index + 1
            break
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = _KEY_VALUE.match(line.strip())
        if match is None:
            raise SkillMarkdownError(f"frontmatter line {index + 1} is not a 'key: value' pair")
        fields[match.group(1).lower()] = _unquote(match.group(2))
    if body_start is None:
        raise SkillMarkdownError("frontmatter block is not terminated by '---'")
    name = fields.get("name", "").strip()
    if not name:
        raise SkillMarkdownError("frontmatter must declare a non-empty 'name'")
    return ParsedSkill(
        name=name,
        description=fields.get("description", "").strip(),
        body="\n".join(lines[body_start:]).strip(),
    )
