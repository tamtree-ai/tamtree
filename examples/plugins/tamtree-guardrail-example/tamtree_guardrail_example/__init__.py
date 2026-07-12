"""Worked-example community-template guardrail plugin (§20.5).

This is the copy-me starting point for authoring a Tamtree plugin: a single
`GuardrailDetector` (`BannedPhraseDetector`) registered through the
`tamtree.guardrails` entry point. It carries a `tamtree-plugin.toml` manifest
inside this package and a contract-conformance test suite, so it is a complete,
publishable plugin in miniature — copy the directory, rename, and replace the
detector's logic with your own.
"""

from tamtree_plugin_sdk import GuardrailDetector

from tamtree_guardrail_example.detector import BannedPhraseDetector

__version__ = "0.1.0"

__all__ = ["DETECTORS", "BannedPhraseDetector"]

# `tamtree.guardrails` entry-point target — one instance per detector,
# registered under its `name` (the same convention as tamtree_guardrails).
DETECTORS: list[GuardrailDetector] = [BannedPhraseDetector()]
