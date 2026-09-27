"""Tamtree's code execution core: `run_code` and the SEC-D1 sandbox under it.

One implementation, two drivers: the product's `SubprocessToolRuntime` on a
self-hosted worker, and the App Runtime agent inside a workspace pod (D16). It
is published so both install the same bytes — the sandbox is a security
boundary, and a boundary with two implementations is two boundaries (D17, S1).

Standard library only, and no other Tamtree package: import-linter Rule 9 and
`tests/test_standalone.py` hold both. Import from the modules —
`tamtree_exec.code_execution`, `tamtree_exec.sandbox`,
`tamtree_exec.app_calling` — this package re-exports nothing, so there is one
path to each name.
"""
