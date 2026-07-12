"""A worked `GuardrailDetector`: block text containing a banned phrase.

This is teaching code — the point is to show the *shape* of a detector, not
to ship a production filter. A plugin author copies this module, renames the
class, and swaps the matching logic for their own. Read it top-to-bottom: the
class vars declare identity and direction, and `check()` is the whole contract.
"""

from typing import ClassVar, Literal

from tamtree_plugin_sdk import DetectorVerdict, GuardrailContext

# Demo phrase — deliberately silly so nobody mistakes it for a real policy.
# Authors override this per-check via `ctx.config["phrases"]` (see below).
DEFAULT_BANNED_PHRASES: tuple[str, ...] = ("shibboleth",)


class BannedPhraseDetector:
    """Block any text that contains one of a configured list of phrases.

    Case-insensitive substring match. The phrase list comes from the per-check
    config (`ctx.config["phrases"]`) when it is a non-empty list of strings,
    otherwise `DEFAULT_BANNED_PHRASES`. Runs on both the *in* and *out* pass.
    """

    # Registry name — how the runtime and rule config address this detector.
    # Keep it entry-point/config-key safe: lowercase, underscore-separated.
    name: ClassVar[str] = "banned_phrase"
    # Which passes this detector runs on: user input (`in`), model output
    # (`out`), or both. A frozenset so the runtime can cheaply test membership.
    passes: ClassVar[frozenset[Literal["in", "out"]]] = frozenset({"in", "out"})

    async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict:
        # Prefer per-check config, but only trust it when it is the shape we
        # expect — a non-empty list of strings. Anything else falls back to the
        # module default, so a malformed rule config can never disable the check.
        configured = ctx.config.get("phrases")
        if (
            isinstance(configured, list)
            and configured
            and all(isinstance(phrase, str) for phrase in configured)
        ):
            phrases: tuple[str, ...] = tuple(configured)
        else:
            phrases = DEFAULT_BANNED_PHRASES

        # Case-insensitive substring match — lower-case once, then scan.
        haystack = text.lower()
        for phrase in phrases:
            if phrase.lower() in haystack:
                # Report the phrase that matched so the audit trail / Inbox can
                # explain the block to a human in plain language.
                return DetectorVerdict(
                    action="block",
                    detail=f"blocked: contains banned phrase {phrase!r}",
                    confidence=1.0,
                )

        # Nothing matched — let the text through untouched.
        return DetectorVerdict(action="allow")
