"""Tamtree built-in guardrail detector pack (first-party plugin).

The WS4 detector table as `GuardrailDetector` implementations, registered
through `tamtree.guardrails` — the kernel ships zero detectors; this pack is
the built-in set, loaded like any community plugin (§17.8).
"""

from tamtree_plugin_sdk import GuardrailDetector

from tamtree_guardrails.detectors import (
    InjectionHeuristicsDetector,
    PiiDetector,
    SchemaDetector,
    SizeFormatDetector,
)
from tamtree_guardrails.judges import (
    GroundednessDetector,
    InjectionLlmDetector,
    ModerationDetector,
    PolicyComplianceDetector,
)

__version__ = "0.1.0.dev0"

__all__ = [
    "DETECTORS",
    "GroundednessDetector",
    "InjectionHeuristicsDetector",
    "InjectionLlmDetector",
    "ModerationDetector",
    "PiiDetector",
    "PolicyComplianceDetector",
    "SchemaDetector",
    "SizeFormatDetector",
]

# `tamtree.guardrails` entry-point target — one instance per detector,
# registered under its `name` (same convention as tamtree_ai.AI_NODES).
DETECTORS: list[GuardrailDetector] = [
    SizeFormatDetector(),
    InjectionHeuristicsDetector(),
    SchemaDetector(),
    PiiDetector(),
    ModerationDetector(),
    InjectionLlmDetector(),
    GroundednessDetector(),
    PolicyComplianceDetector(),
]
