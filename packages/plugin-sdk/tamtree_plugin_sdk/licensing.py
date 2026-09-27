"""Shared lifecycle-metadata helpers for the §17.8 plugin manifest and the
§17.9 template manifest — `license`/`publisher`/`homepage`/`repository`.

These fields are the R10 marketplace freeze (gap-analysis DP-A): append-only,
costless now, and the inputs a future registry listing renders. The license
check is deliberately **warn-only** — the full SPDX list is large and evolves,
so we validate the *shape* of a license expression (SPDX-id-shaped tokens
joined by AND/OR/WITH) rather than membership, and never block a manifest on it.
"""

import re
import warnings

# An SPDX license expression is one-or-more identifier tokens joined by the
# AND/OR/WITH operators, optionally parenthesized. A token looks like
# "Apache-2.0", "MIT", "GPL-2.0-or-later", "LicenseRef-Acme". This checks the
# token shape, not membership in the SPDX list.
_SPDX_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]*$")
_SPDX_OPERATORS = frozenset({"AND", "OR", "WITH"})


class ManifestWarning(UserWarning):
    """A manifest parses, but a field is questionable (e.g. a non-SPDX license)."""


def looks_like_spdx(expr: str) -> bool:
    """True if `expr` has the shape of an SPDX license expression."""
    tokens = expr.replace("(", " ").replace(")", " ").split()
    if not tokens:
        return False
    return all(tok in _SPDX_OPERATORS or bool(_SPDX_TOKEN.match(tok)) for tok in tokens)


def warn_if_not_spdx(license_expr: str | None, *, source: str) -> None:
    """Emit a `ManifestWarning` (never raise) if a declared license is malformed."""
    if license_expr is not None and not looks_like_spdx(license_expr):
        warnings.warn(
            f"{source}: license {license_expr!r} is not a recognizable SPDX identifier",
            ManifestWarning,
            stacklevel=2,
        )
