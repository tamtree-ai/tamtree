"""Lint docs/ prose against the writing guide (docs/contributing/ship-it/writing-docs.md).

Fails on:
  - an em dash or en dash in prose (humanizer §8);
  - an internal planning code (§N, WSn, Dn, Pn.n, SEC-*, a commit SHA) outside
    contributing/;
  - a page in a reader tab (get-started/, user-guide/, developer-guide/,
    self-hosting/) with no `!!! info "Before you start"` box near the top.
    Section landing pages (index.md) are exempt.

Also fails on a code fence that is never closed, on a redirect whose old URL is now a real page's
URL (the redirect file would overwrite the page), and on a page under docs/ that
mkdocs.yml's nav does not list: the
strict build only logs that at INFO, so a new page could ship unreachable.

Warns on weaker patterns a person should look at but may keep: stock words
(humanizer §12), not-X-but-Y shapes (§1), and chatbot residue (§22).

Code blocks, inline code, link targets and bare URLs are not prose and are
skipped. A line that quotes the app's own text, dash included, can end with
`<!-- docs-lint: quote -->` to skip the dash and internal-code checks on that
line only. adr/ (immutable), architecture.md (normative spec), reference/
(generated) and the deployment review (a dated record, verified at one commit)
are out of scope.

scripts/docs_lint_pending.txt is optional. During a large rewrite, list the
pages not yet rewritten there, one path per line under docs/: their failures
print as warnings until they are, and each rewrite removes its page from the
file. Delete the file when it is empty; with no file, every page is checked.
Usage: `python scripts/docs_lint.py [--all-warnings]`.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOCS = REPO / "docs"
PENDING_FILE = REPO / "scripts" / "docs_lint_pending.txt"
MKDOCS_YML = REPO / "mkdocs.yml"
NAV_ENTRY = re.compile(r"^\s*-\s+(?:.*?:\s+)?\"?(\S+?\.md)\"?\s*$")

OUT_OF_SCOPE = (
    "adr/",
    "reference/",
    "architecture.md",
    "contributing/ship-it/deployment-review.md",
)
READER_TABS = ("get-started/", "user-guide/", "developer-guide/", "self-hosting/")
BOX = re.compile(r'^!!! info "Before you start"')
BOX_WITHIN_LINES = 15

DASH = re.compile(r"[\u2014\u2013]| -- ")  # em dash, en dash
CODES = [
    (re.compile(r"§\s?\d"), "section code (§N)"),
    (re.compile(r"\bWS\d\b"), "workstream code (WSn)"),
    (re.compile(r"\bP\d{1,2}\.\d{1,2}\b"), "roadmap code (Pn.n)"),
    (re.compile(r"\bSEC-[A-Z]\d*\b"), "security code (SEC-*)"),
    (re.compile(r"\bD\d{1,2}\b"), "decision code (Dn)"),
    (re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,12}\b"), "commit SHA"),
]
STOCK_WORDS = re.compile(
    r"\b(actually|additionally|align(s|ed)? with|bolster(ed|s)?|crucial|deep dive|delve|enduring|"
    r"enhance[sd]?|garner(ed|s)?|interplay|intricate|intricacies|landscape|meticulous(ly)?|"
    r"pivotal|quietly|showcas(e|es|ed|ing)|tapestry|testament|underscore[sd]?|valuable|vibrant)\b",
    re.IGNORECASE,
)
CONTRAST = re.compile(
    r"\bnot (just|only|merely)\b|\bit'?s not\b[^.]{1,60}\bit'?s\b|, not an? \w+",
    re.IGNORECASE,
)
CHATBOT = re.compile(r"\b(let me know|I hope (this|that)|great question|certainly!)", re.IGNORECASE)

FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")
LINK_TARGET = re.compile(r"\]\([^)]*\)")
URL = re.compile(r"https?://\S+")
HTML_COMMENT = re.compile(r"<!--.*?-->")
QUOTE_MARK = "<!-- docs-lint: quote -->"


def unclosed_fence(text: str) -> int | None:
    """Line number of a code fence that is never closed, or None. The strict
    build accepts one silently and the rest of the page renders as code."""
    fence: str | None = None
    opened = 0
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if not match:
            continue
        if fence is None:
            fence, opened = match.group(1), number
        elif match.group(1) == fence:
            fence = None
    return opened if fence is not None else None


def prose_lines(text: str) -> list[tuple[int, str, bool]]:
    """Each prose line with its number and whether it is marked as a quote;
    code, link targets and URLs blanked."""
    out: list[tuple[int, str, bool]] = []
    fence: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = marker
            elif marker == fence:
                fence = None
            continue
        if fence is not None:
            continue
        quote = QUOTE_MARK in line
        line = HTML_COMMENT.sub("", line)
        line = INLINE_CODE.sub("``", line)
        line = LINK_TARGET.sub("]()", line)
        line = URL.sub("", line)
        out.append((number, line, quote))
    return out


def load_pending() -> set[str]:
    if not PENDING_FILE.exists():
        return set()
    return {
        line.strip()
        for line in PENDING_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def page_url(rel: str) -> str:
    stem = rel[:-3]
    return stem[: -len("index")] if stem == "index" or stem.endswith("/index") else stem + "/"


def redirect_sources() -> list[str]:
    text = MKDOCS_YML.read_text(encoding="utf-8")
    block = text[text.index("redirect_maps:") : text.index("\nmarkdown_extensions")]
    return re.findall(r"^\s+(\S+\.md):\s+\S+\.md\s*$", block, re.M)


def nav_pages() -> set[str]:
    text = MKDOCS_YML.read_text(encoding="utf-8")
    nav = text[text.index("\nnav:") :]
    return {m.group(1) for line in nav.splitlines() if (m := NAV_ENTRY.match(line))}


def lint(path: Path, rel: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    text = path.read_text(encoding="utf-8")
    lines = prose_lines(text)
    open_at = unclosed_fence(text)
    if open_at is not None:
        errors.append(f"docs/{rel}:{open_at}: code fence opened here is never closed")
    codes_apply = not rel.startswith("contributing/")

    for number, line, quote in lines:
        where = f"docs/{rel}:{number}"
        if re.match(r"\s*,\s", line):
            errors.append(f"{where}: line starts with a stray comma")
        if DASH.search(line) and not quote:
            errors.append(f"{where}: dash in prose; use a full stop, comma, colon or brackets")
        if codes_apply and not quote:
            for pattern, name in CODES:
                if pattern.search(line):
                    errors.append(f"{where}: internal {name} in a reader page")
        for pattern, name in (
            (STOCK_WORDS, "stock word"),
            (CONTRAST, "not-X-but-Y shape"),
            (CHATBOT, "chatbot residue"),
        ):
            hit = pattern.search(line)
            if hit:
                warnings.append(f"{where}: {name} '{hit.group(0)}'")

    if rel.startswith(READER_TABS) and not rel.endswith("index.md"):
        head = text.splitlines()[:BOX_WITHIN_LINES]
        if not any(BOX.match(line) for line in head):
            errors.append(
                f"docs/{rel}:1: no 'Before you start' box in the first {BOX_WITHIN_LINES} lines"
            )
    return errors, warnings


def main() -> int:
    pending = load_pending()
    errors: list[str] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for path in sorted(DOCS.rglob("*.md")):
        rel = path.relative_to(DOCS).as_posix()
        if rel.startswith(OUT_OF_SCOPE):
            continue
        seen.add(rel)
        page_errors, page_warnings = lint(path, rel)
        if rel in pending:
            page_warnings = page_errors + page_warnings
            page_errors = []
        errors += page_errors
        warnings += page_warnings

    in_nav = nav_pages()
    urls = {page_url(p.relative_to(DOCS).as_posix()) for p in DOCS.rglob("*.md")}
    for source in redirect_sources():
        if page_url(source) in urls:
            errors.append(
                f"mkdocs.yml: redirect from '{source}' is served at the same URL as a real page"
                " and would overwrite it; remove the redirect"
            )
    for path in sorted(DOCS.rglob("*.md")):
        rel = path.relative_to(DOCS).as_posix()
        if rel not in in_nav:
            errors.append(f"docs/{rel}:1: not listed in mkdocs.yml nav")

    stale = sorted(pending - seen)
    for rel in stale:
        errors.append(f"scripts/docs_lint_pending.txt: '{rel}' is not a page; remove it")

    show_all = "--all-warnings" in sys.argv
    pending_warnings = sum(1 for w in warnings if w.split(":")[0][5:] in pending)
    for line in warnings:
        if show_all or line.split(":")[0][5:] not in pending:
            print(f"warning: {line}")
    for line in errors:
        print(f"error: {line}")
    rewritten = len(seen - pending)
    print(
        f"docs-lint: {rewritten} pages checked, {len(pending & seen)} still pending rewrite "
        f"({pending_warnings} warnings hidden; --all-warnings shows them), "
        f"{len(errors)} errors"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
