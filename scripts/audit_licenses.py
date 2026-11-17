"""§18.3 dependency license audit (CI-enforced).

Usage: audit_licenses.py <pip-licenses.json> <pnpm-licenses.json>

Fails (exit 1) on any forbidden or unknown license. Exceptions are explicit
per-package pins recorded below — each needs legal sign-off before v0.1
(tracked in ROADMAP session notes).
"""

import json
import sys
from pathlib import Path

ALLOWED = {
    "MIT",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
    "PSF-2.0",
    "PostgreSQL",
    "Zlib",
    "Unlicense",
    "0BSD",
    "Python-2.0",
    "CC0-1.0",
}

FORBIDDEN_MARKERS = (
    "GPL",  # catches GPL, LGPL, AGPL
    "SSPL",
    "BUSL",
    "SUL",
    "FAIR-CODE",
    "COMMONS-CLAUSE",
    "ELASTIC",
)

# pip-licenses classifier spellings -> SPDX
NORMALIZE = {
    "MIT LICENSE": "MIT",
    "APACHE SOFTWARE LICENSE": "Apache-2.0",
    "BSD LICENSE": "BSD-3-Clause",
    "ISC LICENSE (ISCL)": "ISC",
    "PYTHON SOFTWARE FOUNDATION LICENSE": "PSF-2.0",
    "PSF": "PSF-2.0",
    "THE UNLICENSE (UNLICENSE)": "Unlicense",
    "ZLIB/LIBPNG LICENSE": "Zlib",
    "MOZILLA PUBLIC LICENSE 2.0 (MPL 2.0)": "MPL-2.0",
    "APACHE LICENSE 2.0": "Apache-2.0",
    "3-CLAUSE BSD LICENSE": "BSD-3-Clause",
}

# Explicit, per-package exceptions — weak/file-level copyleft or vetted
# permissive licenses consumed unmodified. Legal sign-off pending (D11-era
# review); anything not pinned here still fails.
EXCEPTIONS: dict[str, str] = {
    "certifi": "MPL-2.0 — file-level copyleft, unmodified CA bundle",
    "pathspec": "MPL-2.0 — dev-only (mypy dependency), unmodified",
    "lightningcss": "MPL-2.0 — dev-only (Vite toolchain), unmodified",
    "lightningcss-darwin-arm64": "MPL-2.0 — platform binary of lightningcss",
    "lightningcss-linux-x64-gnu": "MPL-2.0 — platform binary of lightningcss",
    "lightningcss-linux-arm64-gnu": "MPL-2.0 — platform binary of lightningcss",
    "lightningcss-win32-x64-msvc": "MPL-2.0 — platform binary of lightningcss",
    "minimatch": "BlueOak-1.0.0 — permissive, OSI-adjacent",
    "lru-cache": "BlueOak-1.0.0 — permissive, OSI-adjacent",
    "hypothesis": "MPL-2.0 — dev-only (test dependency), unmodified",
    "orjson": "MPL-2.0 AND (Apache-2.0 OR MIT) — file-level copyleft, unmodified",
    "tqdm": "MPL-2.0 AND MIT — file-level copyleft, unmodified",
    "regex": "Apache-2.0 AND CNRI-Python — permissive, OSI-approved",
    "pillow": "MIT-CMU — permissive (HPND family)",
    "@csstools/color-helpers": "MIT-0 — permissive, no attribution required",
    "@csstools/css-syntax-patches-for-csstree": "MIT-0 — permissive, no attribution required",
    # Mislabelled metadata: the declared licence is permissive, the field the
    # report reads is not.
    "fastembed": "Apache-2.0 — License field and upstream; classifier says Other/Proprietary",
    "py_rust_stemmers": "MIT — bundled LICENSE file; the wheel declares no licence metadata",
    "tiktoken": "MIT — the License field holds the full MIT text, not an identifier",
}


def normalize(expression: str) -> str:
    return NORMALIZE.get(expression.strip().upper(), expression.strip())


def token_allowed(token: str) -> bool:
    return normalize(token) in ALLOWED


def expression_allowed(expression: str) -> bool:
    """AND requires all sides allowed; OR requires any side allowed."""
    expression = normalize(expression)
    if expression in ALLOWED:
        return True
    if "; " in expression:
        # pip-licenses joins several classifiers with "; ". Treated as AND so a
        # package passes only when every licence it lists is allowed.
        return all(expression_allowed(part) for part in expression.split("; "))
    if " OR " in expression:
        return any(token_allowed(t) for t in expression.split(" OR "))
    if " AND " in expression:
        return all(token_allowed(t) for t in expression.split(" AND "))
    return False


# Pins that override a forbidden marker. Kept apart from EXCEPTIONS so a copyleft
# licence is never waved through by accident: each one is a named decision.
FORBIDDEN_EXCEPTIONS: dict[str, str] = {
    # The crew checkpointer (langgraph-checkpoint-postgres) needs psycopg.
    # LGPL library imported unmodified as an ordinary pip dependency, so users
    # can replace it; no psycopg source is vendored or changed.
    "psycopg": "LGPL-3.0-only — unmodified library dependency (crew checkpointer)",
    "psycopg-binary": "LGPL-3.0-only — binary wheel of psycopg",
    "psycopg-pool": "LGPL-3.0-only — psycopg's connection pool",
}


def check(name: str, expression: str, violations: list[str]) -> None:
    if name in FORBIDDEN_EXCEPTIONS:
        return
    upper = expression.upper()
    if any(marker in upper for marker in FORBIDDEN_MARKERS):
        violations.append(f"FORBIDDEN  {name}: {expression}")
        return
    if expression_allowed(expression):
        return
    if name in EXCEPTIONS:
        return
    violations.append(f"UNKNOWN    {name}: {expression} (not in allowlist, no exception pin)")


def main(py_report: Path, js_report: Path) -> int:
    violations: list[str] = []

    for dist in json.loads(py_report.read_text()):
        check(dist["Name"], dist["License"], violations)

    for license_expr, packages in json.loads(js_report.read_text()).items():
        for package in packages:
            check(package["name"], license_expr, violations)

    if violations:
        print("License audit FAILED (§18.3):")
        for violation in sorted(set(violations)):
            print(f"  {violation}")
        return 1
    print("License audit passed (§18.3 allowlist).")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
