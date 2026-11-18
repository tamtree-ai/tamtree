"""Dependency vulnerability gate (security sweep 2026-11-17, S4 / SEC4).

Usage: deps_audit.py [--ignore-file security/audit-ignore.toml]

Runs two audits and fails (exit 1) on anything not explicitly accepted:

* **Python** — `pip-audit` over `uv export --frozen` (every workspace package,
  dev groups included: the lock is what a build installs from).
* **npm** — `pnpm audit --prod`, high and critical only. Dev/build tooling
  (vite, vitest, eslint) never reaches a browser or a server, so it does not
  gate; run plain `pnpm audit` to see it.

An accepted advisory lives in the ignore file with a **reason** and an
**expiry date**. An expired entry fails the gate, so an acceptance is a
decision that must be re-made, not a permanent silence — the 2026-09-27 audit
cleaned these dependencies once and, with no gate, they drifted back within
seven weeks. An entry that no longer matches anything is reported as stale.

Needs network (PyPI/OSV, the npm registry), so it is a separate target —
`make deps-audit` — and a weekly scheduled workflow, not part of offline
`make ci`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IGNORE_FILE = ROOT / "security" / "audit-ignore.toml"
PIP_AUDIT = "pip-audit==2.10.1"
NPM_GATING_SEVERITIES = frozenset({"high", "critical"})
ECOSYSTEMS = ("python", "npm")


@dataclass(frozen=True)
class Finding:
    ecosystem: str
    package: str
    version: str
    id: str
    aliases: tuple[str, ...] = ()
    detail: str = ""


@dataclass
class IgnoreEntry:
    ecosystem: str
    package: str
    ids: tuple[str, ...]
    reason: str
    expires: dt.date
    version: str | None = None
    used: bool = field(default=False, compare=False)

    def label(self) -> str:
        pinned = f"=={self.version}" if self.version else ""
        return f"{self.ecosystem}:{self.package}{pinned} {list(self.ids)}"

    def matches(self, finding: Finding) -> bool:
        if finding.ecosystem != self.ecosystem:
            return False
        if _norm(finding.package) != _norm(self.package):
            return False
        # A version-pinned acceptance lapses on the next bump, so the new
        # version is judged afresh instead of inheriting the old reasoning.
        if self.version is not None and finding.version != self.version:
            return False
        if "*" in self.ids:
            return True
        return bool({finding.id, *finding.aliases} & set(self.ids))


def _norm(name: str) -> str:
    return name.lower().replace("_", "-")


def load_ignores(path: Path) -> list[IgnoreEntry]:
    """Parse the ignore file; a malformed entry is an error, not a skip —
    an acceptance with no reason or no expiry is exactly what this refuses."""
    if not path.exists():
        return []
    data = tomllib.loads(path.read_text())
    entries: list[IgnoreEntry] = []
    for ecosystem in ECOSYSTEMS:
        for i, raw in enumerate(data.get(ecosystem, [])):
            where = f"{path.name} [[{ecosystem}]] #{i + 1}"
            reason = str(raw.get("reason", "")).strip()
            expires = raw.get("expires")
            ids = raw.get("ids")
            if not raw.get("package"):
                raise ValueError(f"{where}: `package` is required")
            if not reason:
                raise ValueError(f"{where}: `reason` is required")
            if not isinstance(expires, dt.date) or isinstance(expires, dt.datetime):
                raise ValueError(f"{where}: `expires` must be a TOML date (YYYY-MM-DD)")
            if not isinstance(ids, list) or not ids:
                raise ValueError(f'{where}: `ids` must be a non-empty list (or ["*"])')
            entries.append(
                IgnoreEntry(
                    ecosystem=ecosystem,
                    package=str(raw["package"]),
                    ids=tuple(str(x) for x in ids),
                    reason=reason,
                    expires=expires,
                    version=str(raw["version"]) if raw.get("version") else None,
                )
            )
    return entries


@dataclass
class Verdict:
    failures: list[Finding]
    expired: list[IgnoreEntry]
    stale: list[IgnoreEntry]

    @property
    def ok(self) -> bool:
        return not self.failures and not self.expired


def evaluate(findings: list[Finding], entries: list[IgnoreEntry], today: dt.date) -> Verdict:
    live = [e for e in entries if e.expires >= today]
    expired = [e for e in entries if e.expires < today]
    failures: list[Finding] = []
    for finding in findings:
        hit = next((e for e in live if e.matches(finding)), None)
        if hit is None:
            failures.append(finding)
        else:
            hit.used = True
    stale = [e for e in live if not e.used]
    return Verdict(failures=failures, expired=expired, stale=stale)


def parse_pip_audit(doc: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    for dep in doc.get("dependencies", []):
        for vuln in dep.get("vulns") or []:
            fixes = ", ".join(vuln.get("fix_versions") or []) or "no fix"
            findings.append(
                Finding(
                    ecosystem="python",
                    package=dep["name"],
                    version=dep.get("version", ""),
                    id=vuln["id"],
                    aliases=tuple(vuln.get("aliases") or ()),
                    detail=f"fix: {fixes}",
                )
            )
    return findings


def parse_pnpm_audit(doc: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    for advisory in (doc.get("advisories") or {}).values():
        if advisory.get("severity") not in NPM_GATING_SEVERITIES:
            continue
        ghsa = advisory.get("github_advisory_id") or str(advisory.get("id"))
        versions = sorted({f.get("version", "") for f in advisory.get("findings", [])})
        findings.append(
            Finding(
                ecosystem="npm",
                package=advisory["module_name"],
                version=",".join(versions),
                id=ghsa,
                aliases=(str(advisory.get("id")),),
                detail=f"{advisory['severity']}, fix: {advisory.get('patched_versions', '?')}",
            )
        )
    return findings


def _run_pip_audit() -> list[Finding]:
    with tempfile.TemporaryDirectory() as tmp:
        req = Path(tmp) / "requirements.txt"
        out = Path(tmp) / "audit.json"
        exported = subprocess.run(
            ["uv", "export", "--frozen", "--no-hashes", "--all-packages", "--no-emit-workspace"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        req.write_text(exported.stdout)
        # pip-audit exits 1 when it finds anything; the JSON is the verdict.
        subprocess.run(
            [
                "uvx",
                PIP_AUDIT,
                "-r",
                str(req),
                "--no-deps",
                "--disable-pip",
                "-f",
                "json",
                "-o",
                str(out),
            ],
            cwd=ROOT,
            check=False,
            capture_output=True,
        )
        if not out.exists():
            raise RuntimeError("pip-audit produced no report (network down?)")
        return parse_pip_audit(json.loads(out.read_text()))


def _run_pnpm_audit() -> list[Finding]:
    # pnpm exits non-zero when it finds anything; the JSON is the verdict.
    result = subprocess.run(
        ["pnpm", "audit", "--prod", "--json"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    try:
        doc = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"pnpm audit produced no JSON: {result.stderr[:400]}") from exc
    return parse_pnpm_audit(doc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ignore-file", type=Path, default=DEFAULT_IGNORE_FILE)
    args = parser.parse_args(argv)

    entries = load_ignores(args.ignore_file)
    findings = _run_pip_audit() + _run_pnpm_audit()
    verdict = evaluate(findings, entries, dt.date.today())

    accepted = len(findings) - len(verdict.failures)
    print(f"deps-audit: {len(findings)} advisories, {accepted} accepted in {args.ignore_file.name}")
    for entry in verdict.stale:
        print(f"  stale (matches nothing, remove it): {entry.label()}")
    for entry in verdict.expired:
        print(f"  EXPIRED {entry.expires}: {entry.label()}: re-decide or bump. ({entry.reason})")
    for finding in verdict.failures:
        print(
            f"  FAIL {finding.ecosystem}:{finding.package}=={finding.version} "
            f"{finding.id} ({finding.detail})"
        )
    if verdict.ok:
        print("deps-audit: ok")
        return 0
    shown = args.ignore_file
    if shown.is_relative_to(ROOT):
        shown = shown.relative_to(ROOT)
    print(
        f"deps-audit: failed. Bump the package, or accept the advisory in {shown} "
        "with a reason and an expiry."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
