"""Conformance + focused tests for the worked-example plugin.

`TestBannedPhraseDetector` subclasses the SDK's `GuardrailDetectorContract`;
pytest collects it (the `Test` prefix) and runs the shared conformance suite
against our detector. The two focused tests below pin the behaviour this
example exists to demonstrate.
"""

from tamtree_guardrail_example import BannedPhraseDetector
from tamtree_plugin_sdk import GuardrailContext
from tamtree_plugin_sdk.testing import GuardrailDetectorContract


class TestBannedPhraseDetector(GuardrailDetectorContract):
    def make_detector(self) -> BannedPhraseDetector:
        return BannedPhraseDetector()


async def test_blocks_banned_phrase() -> None:
    ctx = GuardrailContext(workspace_id="ws", direction="in")
    verdict = await BannedPhraseDetector().check("... shibboleth ...", ctx)
    assert verdict.action == "block"


async def test_allows_clean_text() -> None:
    ctx = GuardrailContext(workspace_id="ws", direction="in")
    verdict = await BannedPhraseDetector().check("a perfectly ordinary sentence", ctx)
    assert verdict.action == "allow"
