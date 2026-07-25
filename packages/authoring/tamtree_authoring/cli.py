"""The authoring CLI — `python -m tamtree_authoring compile [path]` (DP-B/B3).

Runs in the developer's own environment. The user-facing `tamtree compile` verb
shells out to this module *as a subprocess*: `tamtree_server` must not import
`tamtree_authoring` (import-linter Rule 6 — no service depends on author code), so
the compile step crosses a process boundary. That boundary is the point: gates and
review only ever see the static YAML this leaves in `dist/`, never author Python.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tamtree_authoring.project import ProjectError, compile_project, write_dist


def _compile(root: Path) -> int:
    try:
        outputs = compile_project(root)
        written = write_dist(root, outputs)
    except ProjectError as exc:
        print(f"compile failed: {exc}", file=sys.stderr)
        return 2
    if not written:
        print("nothing to compile — add a build target to tamtree.yaml")
        return 0
    print(f"compiled {len(written)} flow(s):")
    for rel in written:
        print(f"  dist/{rel}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tamtree_authoring")
    sub = parser.add_subparsers(dest="command", required=True)
    compile_cmd = sub.add_parser("compile", help="compile a code project's flows to dist/")
    compile_cmd.add_argument("path", nargs="?", default=".", help="project root (default: cwd)")
    args = parser.parse_args(argv)
    if args.command == "compile":
        return _compile(Path(args.path).resolve())
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
