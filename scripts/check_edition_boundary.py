"""Edition boundary check: the core never names an application extension,
nor any particular hosted deployment of Tamtree.

The core offers hooks with open defaults. It may not import, name or point at
the code that fills them, so that code can live in another repository and the
core builds, tests and ships without it.

This scans the published tree (what git tracks, never a gitignored file) for
the strings that would tie the two together.
A hit is an error unless `scripts/edition_boundary_allow.txt` lists it as
`path:rule`. The allow-list is for text that describes the boundary itself; a
new entry needs the same review as the hit it permits.

Run from the repository root: `python3 scripts/check_edition_boundary.py`.
`--list` prints every hit in allow-list form, to seed or audit the file.
"""

import re
import sys
from pathlib import Path

from text_scan import published_files, run_check

ROOTS = (
    "packages",
    "plugins",
    "docs",
    "clients",
    "schemas",
    "examples",
    "e2e",
    "deploy",
    ".github",
    "README.md",
    "RELEASING.md",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "GOVERNANCE.md",
    "TRADEMARKS.md",
    "CONTRIBUTOR_LICENSE_AGREEMENT.md",
)
ALLOW_FILE = Path("scripts/edition_boundary_allow.txt")

# rule name -> pattern. A rule name is what the allow-list cites.
RULES: dict[str, re.Pattern[str]] = {
    # The extension's Python package.
    "python-package": re.compile(r"tamtree[_-]ee\b"),
    # The extension's JavaScript packages.
    "js-package": re.compile(r"@tamtree/ee-"),
    # A path into the extension's folder: `ee/` as a whole path segment.
    "folder": re.compile(r"(?<![A-Za-z0-9_.\-])ee/"),
    # A feature built in the extension, by its product name, table prefix or
    # mount point. The bare word is ordinary English ("help desk") and stays
    # allowed; these three forms are not.
    "feature-name": re.compile(r"knowledge[ _\-]?desk|\bdesk_[a-z]|/x/desk\b", re.IGNORECASE),
    # A particular hosted deployment of Tamtree: its host, bucket, role,
    # private repository or product name, or the provider it runs on. The
    # core is a self-hostable product; how one operator hosts it is not its
    # business. `tamtree-cloud-functions` (an AWS policy name for the
    # Functions feature) and `tamtree-app-runtime` are not deployments.
    "hosted-deployment": re.compile(
        r"tamtree-app(?![\w-])|tamtree-app-assets|tamtree-broker"
        r"|tamtree[-_ ]cloud(?!-functions)|lightsail",
        re.IGNORECASE,
    ),
}


def main(argv: list[str]) -> int:
    return run_check(
        argv,
        name="edition boundary check",
        what="the core names an application extension or a deployment.",
        fix=f"Remove the reference, or list it in {ALLOW_FILE} if it describes the boundary.",
        files=published_files(ROOTS),
        rules=RULES,
        allow_file=ALLOW_FILE,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
