"""P4.8 interim synchronous skill scan (WS3, D6).

Checks = secret/credential patterns + entropy + size. Runs inline on
skill create/edit and sets `scan_status` to `clean` or `quarantined`
immediately; the full async `SkillScanWorkflow` (injection heuristics
reusing the guardrail detectors, re-scan on policy change) lands P7.8
and reuses these checks.

Findings never contain the matched secret itself — they are stored in
`skill_versions.scan_findings` and rendered in the Skills UI, so echoing
the credential back would defeat the scan (SEC-B3 spirit: secrets never
in API responses).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Literal

from pydantic import BaseModel

__all__ = [
    "ENTROPY_MIN_LENGTH",
    "ENTROPY_THRESHOLD",
    "MAX_SKILL_BYTES",
    "ScanFinding",
    "ScanResult",
    "scan_skill_markdown",
]

# §WS3 size limit for one SKILL.md version. Prompt modules are prose;
# anything bigger is either data smuggling or a mistake.
MAX_SKILL_BYTES = 64 * 1024

# High-entropy detection: candidate tokens of at least this length from a
# base64/hex-ish alphabet, flagged above this Shannon entropy (bits/char).
# 4.2 sits above pure-hex content (git SHAs, UUIDs ≈ 4.0) but below random
# base64 secrets (≈ 4.6+) — validated against the golden corpus in
# tests/data/skillscan/.
ENTROPY_MIN_LENGTH = 24
ENTROPY_THRESHOLD = 4.2

# Entropy required on the value of a `key = "..."`-style assignment before
# it counts as a credential (placeholders like `your-api-key-here` stay
# clean).
_ASSIGNMENT_ENTROPY_THRESHOLD = 3.5

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_access_key_id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "github_token",
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b"),
    ),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("openai_api_key", re.compile(r"\bsk-[A-Za-z0-9_-]{32,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    (
        "jwt",
        re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    ),
)

# No leading \b: env-style names (ACME_API_KEY) put a word char before the
# keyword, which a boundary anchor would miss.
_ASSIGNMENT_PATTERN = re.compile(
    r"(?i)(?:api[_-]?key|secret|password|passwd|token|credential)s?"
    r"[\"']?\s*[:=]\s*[\"']?([A-Za-z0-9+/=_-]{16,})[\"']?"
)

_WORD_PATTERN = re.compile(r"\S+")
_TOKEN_PATTERN = re.compile(rf"[A-Za-z0-9+/=_-]{{{ENTROPY_MIN_LENGTH},}}")


class ScanFinding(BaseModel):
    rule: str
    detail: str  # human-readable; never contains the matched content


class ScanResult(BaseModel):
    status: Literal["clean", "quarantined"]
    findings: list[ScanFinding]


def _shannon_entropy(value: str) -> float:
    """Empirical Shannon entropy in bits per character."""
    if not value:
        return 0.0
    counts = Counter(value)
    total = len(value)
    return -sum((n / total) * math.log2(n / total) for n in counts.values())


def _entropy_findings(content: str) -> list[ScanFinding]:
    findings: list[ScanFinding] = []
    for word_match in _WORD_PATTERN.finditer(content):
        word = word_match.group()
        if "://" in word:  # URLs carry long low-signal path/query segments
            continue
        for token_match in _TOKEN_PATTERN.finditer(word):
            token = token_match.group()
            entropy = _shannon_entropy(token)
            if entropy >= ENTROPY_THRESHOLD:
                findings.append(
                    ScanFinding(
                        rule="high_entropy",
                        detail=(
                            f"high-entropy string ({len(token)} chars, "
                            f"{entropy:.2f} bits/char) looks like a credential"
                        ),
                    )
                )
    return findings


def scan_skill_markdown(content_md: str) -> ScanResult:
    """Scan one SKILL.md version (frontmatter included) synchronously."""
    findings: list[ScanFinding] = []

    size = len(content_md.encode("utf-8"))
    if size > MAX_SKILL_BYTES:
        findings.append(
            ScanFinding(
                rule="size",
                detail=f"content is {size} bytes; the limit is {MAX_SKILL_BYTES} bytes",
            )
        )

    for rule, pattern in _SECRET_PATTERNS:
        if pattern.search(content_md):
            findings.append(
                ScanFinding(rule=rule, detail=f"matches the {rule.replace('_', ' ')} pattern")
            )

    for match in _ASSIGNMENT_PATTERN.finditer(content_md):
        value = match.group(1)
        if _shannon_entropy(value) >= _ASSIGNMENT_ENTROPY_THRESHOLD:
            findings.append(
                ScanFinding(
                    rule="assigned_secret",
                    detail=f"a credential-named field is assigned a {len(value)}-char literal",
                )
            )

    findings.extend(_entropy_findings(content_md))

    return ScanResult(status="quarantined" if findings else "clean", findings=findings)
