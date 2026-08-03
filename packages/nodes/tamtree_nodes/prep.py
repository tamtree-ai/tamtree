"""P7.3 (D-K14, D-K16) content preparation — what happens between parse and chunk.

Three independent things, in one config block because they share a position in
the pipeline and a place in the config fingerprint:

* **`redact`** (D-K16) strips PII and secrets from the parsed text *before*
  anything else sees it. Orthogonal to `mode`: it can be on with `mode: none`,
  and it runs first precisely so a raw secret never reaches a remote summarizer
  or a user's prep script.
* **`summarize`** condenses the document through a chat model, either replacing
  the text that gets chunked or riding alongside it as an abstract.
* **`code`** hands the text to a user script in the Code-node sandbox.

The config parsing and the redaction live here, in `packages/nodes`, beside the
parse and chunk helpers they sit between. The two model-calling halves do not:
`summarize` needs the LiteLLM router (`packages/ai`) and `code` needs the tool
registry, so both are driven by `ServerIngestor`, which already owns those seams.

**Redaction reuses the guardrails detector and adds no second regex set.** The
`pii` detector is resolved through the plugin registry rather than imported —
`tamtree-server` does not depend on `tamtree-guardrails`, and the registry is the
one path core resolves an extension family through (the same choice
`policies_api.preview_policy` documents). A deployment without it that asks for
redaction is refused loudly rather than silently indexing secrets.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "DEFAULT_SUMMARIZE_PROMPT",
    "PREP_MODES",
    "REDACTION_TOKEN_PATTERN",
    "PrepConfig",
    "Redactor",
    "count_redactions",
    "prep_config_from",
    "redact_blocks",
    "redact_metadata",
]

#: What a document's text may be put through. `none` is the default and the
#: pre-P7.3 behaviour exactly.
PREP_MODES = ("none", "summarize", "code")

#: How a summary is used. `replace` chunks the summary instead of the document;
#: `abstract` keeps the full text and carries the summary as metadata.
_OUTPUT_MODES = ("replace", "abstract")

#: The detector's own replacement token, e.g. `[REDACTED:email]`. Matched rather
#: than re-invented: `_redact_pii` emits this format, so counting occurrences in
#: the redacted text is how per-kind counts are derived without the detector
#: needing to return them. Do not define a second token format anywhere.
REDACTION_TOKEN_PATTERN = re.compile(r"\[REDACTED:([a-z_]+)\]")

#: A summarize prompt that says what to keep rather than what to remove — a
#: model told only to "be brief" drops the numbers and names a knowledge base
#: exists to answer questions about.
DEFAULT_SUMMARIZE_PROMPT = (
    "Condense this document, preserving key facts, names, and numbers. Keep headings."
)


@dataclass(frozen=True)
class PrepConfig:
    """The `prep` block, normalized. Invalid values fall back to the default
    rather than raising: this is read on the ingest path, where refusing a
    document because a stored config has drifted would strand it with no way
    for the user to see why."""

    redact: bool = False
    mode: str = "none"
    profile: str = ""
    prompt: str = ""
    output: str = "replace"
    script: str = ""

    @property
    def is_noop(self) -> bool:
        """True when this document takes exactly the pre-P7.3 path — which is
        what keeps the whole feature additive (BC1)."""
        return not self.redact and self.mode == "none"

    def fingerprint_payload(self) -> dict[str, Any]:
        """What joins the config fingerprint (6.1).

        Everything, because every field changes what the stored chunks are: the
        prompt as much as the mode, and `redact` most of all — toggling it must
        force a re-embed or the vectors keep the secrets the user just asked to
        remove.
        """
        return {
            "redact": self.redact,
            "mode": self.mode,
            "profile": self.profile,
            "prompt": self.prompt,
            "output": self.output,
            "script": self.script,
        }


def prep_config_from(*sources: Any) -> PrepConfig:
    """The effective prep config: later sources override earlier ones.

    Called as `prep_config_from(kb_prep, document_prep)` — the KB sets the
    default for its documents and a single source may override it, which is what
    lets one API source be summarized while the PDFs beside it are not.
    A source that sets *nothing* inherits the KB's block wholesale rather than
    resetting it to defaults, so an empty dict is genuinely "no opinion".
    """
    merged: dict[str, Any] = {}
    for source in sources:
        if isinstance(source, dict):
            merged.update(source)
    mode = str(merged.get("mode") or "none").strip().lower()
    output = str(merged.get("output") or "replace").strip().lower()
    return PrepConfig(
        redact=bool(merged.get("redact")),
        mode=mode if mode in PREP_MODES else "none",
        profile=str(merged.get("profile") or ""),
        prompt=str(merged.get("prompt") or ""),
        output=output if output in _OUTPUT_MODES else "replace",
        script=str(merged.get("script") or ""),
    )


def count_redactions(text: str) -> dict[str, int]:
    """Per-kind counts, read back off the tokens the detector left behind.

    **Counts, never values** (D-K16): the provenance a user needs is "three
    emails were removed from this document", and storing the emails to prove it
    would defeat the feature it is proving.
    """
    counts: dict[str, int] = {}
    for kind in REDACTION_TOKEN_PATTERN.findall(text):
        counts[kind] = counts.get(kind, 0) + 1
    return counts


async def redact_metadata(metadata: dict[str, Any], redact: "Redactor") -> dict[str, Any]:
    """Redact the string *values* of a metadata mapping; keys are left alone.

    P4's field mapping can pull an email address into a filterable attribute, so
    metadata is as much a place a secret ends up as the text is. Keys are not
    touched because a key is a schema, not data — redacting one would make the
    filter that reads it stop matching.

    Non-string values pass through: a number or a boolean cannot carry a
    pattern, and coercing them to strings to check would change their type in
    the store.

    Counting is the `Redactor`'s, not done again here — tallying at both levels
    is how a "3 emails removed" badge quietly becomes six.
    """
    out: dict[str, Any] = {}
    for key, value in metadata.items():
        out[key] = await redact(value) if isinstance(value, str) and value else value
    return out


@dataclass
class Redactor:
    """A callable that redacts one string, plus the running per-kind tally.

    Stateful on purpose: redaction happens in a dozen places across one ingest —
    every block, every piece, every metadata value — and threading counts back
    from each of them would be a lot of plumbing for one number the caller wants
    summed anyway.
    """

    #: `async (str) -> str`. Async because the thing behind it is a
    #: `GuardrailDetector.check`, whose contract is async even where the
    #: implementation is pure regex — adapting it to a sync call would mean
    #: driving an event loop from inside one, which is the bug this shape
    #: avoids rather than a style preference.
    redact_one: Any
    counts: dict[str, int] = field(default_factory=dict)

    async def __call__(self, text: str) -> str:
        if not text:
            return text
        redacted = str(await self.redact_one(text))
        if redacted != text:
            for kind, count in count_redactions(redacted).items():
                self.counts[kind] = self.counts.get(kind, 0) + count
        return redacted

    @property
    def total(self) -> int:
        return sum(self.counts.values())

    def summary(self) -> str:
        """`"2 email, 1 card"` — the detail a guardrail event carries, in the
        detector's own vocabulary so the log reads identically whichever layer
        did the redacting."""
        return ", ".join(f"{count} {kind}" for kind, count in sorted(self.counts.items()))


async def redact_blocks(blocks: Sequence[Any], redact: Redactor) -> list[Any]:
    """Redact each parsed block's text in place of the original.

    Applied to blocks rather than to one joined string so headings and page
    numbers survive: the block *is* the structure chunking reads, and flattening
    it here to redact would cost the heading path every chunk carries.
    """
    from dataclasses import replace

    return [replace(block, text=await redact(block.text)) for block in blocks]
