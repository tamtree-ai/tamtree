# Code-node + curated-tool security tests (ST-1 … ST-16)

The threat model these come from is `05-security-guardrails.md` in the planning
repo's `changes/2026-07-17-code-node-improvements/`. This file is the product
repo's copy of the **index only** — the list of controls that must have a live
test — so the traceability meta-test (`test_st_traceability.py`) can run without
reaching outside the repo.

Rules (DoD-6):

- Every row below must have at least one test whose name contains its ST id.
  `test_st_traceability.py` fails the build otherwise, in either direction:
  a row without a test, or an `st_` test whose id is not a row here.
- Tests are marked `code_security` and run in the standard gates on every commit.
- Never delete an ST to make a build pass. If a control genuinely changes, change
  the row and the test in the same commit, and say why in the message.
- Any PR touching code execution adds or updates its ST in the same PR.

| ST | Control | Where the test lives | Landed |
|---|---|---|---|
| ST-1 | Socket attempt fails closed at `network: off`, both languages | `test_sandbox_security.py` | T2.4 |
| ST-2 | Worker filesystem is unreachable from user code | `test_sandbox_security.py` | T2.1 |
| ST-3 | Credential material cannot be resolved into Input Data | `packages/server/tests/test_code_run.py` | T1.4 |
| ST-4 | Fork bomb, alloc bomb, and giant output all die within limits | `test_sandbox_security.py` | T2.1 |
| ST-5 | Hash mismatch and sdist-only packages refuse to install | `packages/server/tests/test_code_package_security.py` | T4.4 |
| ST-6 | A package opening a socket at import is denied at run time | `../test_code_packages.py` | T3.2 |
| ST-7 | Generated code hits the same walls as hand-written code | `packages/server/tests/test_studio_codegen.py` | T4.1 |
| ST-8 | Log lines with ANSI and markup render inert | `test_sandbox_security.py` + `packages/server/tests/test_code_run.py` | T1.3 |
| ST-9 | RLS matrix + cross-tenant leakage on package sets | `packages/server/tests/test_code_package_rls.py` | T4.4 |
| ST-10 | A tampered package-cache entry is rebuilt, not reused | `packages/server/tests/test_code_package_security.py` | T4.4 |
| ST-11 | Hosted profile refuses to execute; self-host unaffected | `test_sandbox_security.py` | T2.3 |
| ST-12 | Hosted profile makes the Run Code endpoint refuse | `packages/server/tests/test_studio_code.py` | T1.4 |
| ST-13 | `bind`/`listen` denied at every level, including `full` | `test_sandbox_security.py` | T2.4 |
| ST-14 | A host off the allowlist is denied at `network: allowlist` | `test_sandbox_security.py` | T2.4 |
| ST-15 | Materialized output paths (traversal, absolute, symlink) stay inside the workdir | `test_sandbox_security.py` | T7 |
| ST-16 | Curated preset argv is a fixed list built from validated ints/enums — a hostile parameter is rejected and never reaches ffmpeg as an arg or filter | `../test_media_security.py` | T7b |

Every ST-1…ST-16 now has a live test; `PENDING_STS` in `test_st_traceability.py`
is empty. It is kept (not deleted) so a future phase can stage a new control the
same way — declare the row, add it to `PENDING_STS`, land the test, remove it.
