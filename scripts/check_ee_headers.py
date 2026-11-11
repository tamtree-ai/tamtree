"""§8 open-core boundary check (CI-enforced).

Every code file under ee/ must carry the commercial header; no file under
packages/ may carry it (packages/ stays Apache-2.0).
"""

import sys
from pathlib import Path

CODE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".sql"}
COMMERCIAL_MARKER = "Tamtree Enterprise Edition"
HEAD_LINES = 5
# Installed dependencies and build output are not our source.
SKIP_PARTS = {"node_modules", ".venv", "dist", "__pycache__"}


def head(path: Path) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8").splitlines()[:HEAD_LINES])
    except UnicodeDecodeError:
        return ""


def main() -> int:
    errors: list[str] = []

    for path in Path("ee").rglob("*"):
        if (
            path.suffix in CODE_SUFFIXES
            and not SKIP_PARTS.intersection(path.parts)
            and COMMERCIAL_MARKER not in head(path)
        ):
            errors.append(f"ee/ file missing commercial header: {path}")

    for path in Path("packages").rglob("*"):
        if (
            path.suffix in CODE_SUFFIXES
            and "node_modules" not in path.parts
            and COMMERCIAL_MARKER in head(path)
        ):
            errors.append(f"packages/ file carries a commercial header: {path}")

    if errors:
        print("ee/ boundary check FAILED (§8):")
        for error in errors:
            print(f"  {error}")
        return 1
    print("ee/ boundary check passed (§8).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
