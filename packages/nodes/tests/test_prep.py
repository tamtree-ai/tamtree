"""P7.3 (D-K14/D-K16) prep config parsing and the redaction helpers.

The model-calling halves are exercised where they run — `ServerIngestor` — since
neither a chat profile nor a sandbox exists at this layer. What is testable here
is the part that decides *whether* anything happens, which is the part a stored
config can quietly get wrong.
"""

from dataclasses import dataclass

from tamtree_nodes.prep import (
    PrepConfig,
    Redactor,
    count_redactions,
    prep_config_from,
    redact_blocks,
    redact_metadata,
)


def _redactor() -> Redactor:
    """A stand-in for the `pii` detector: the real one is a registry extension,
    and this file must not reach for one to test the plumbing around it."""

    async def redact_one(text: str) -> str:
        return text.replace("a@b.com", "[REDACTED:email]").replace("4242", "[REDACTED:card]")

    return Redactor(redact_one=redact_one)


def test_nothing_configured_is_the_pre_p73_pipeline() -> None:
    assert prep_config_from({}, {}).is_noop
    assert prep_config_from(None, None).is_noop
    assert PrepConfig().is_noop


def test_redaction_alone_is_a_real_configuration() -> None:
    """`redact` is orthogonal to `mode` — on with `mode: none` is the commonest
    setting there is, and a config model that made them one field would make it
    unexpressible."""
    config = prep_config_from({"redact": True})
    assert config.redact is True
    assert config.mode == "none"
    assert not config.is_noop


def test_a_document_overrides_its_knowledge_base() -> None:
    config = prep_config_from(
        {"redact": True, "mode": "summarize", "prompt": "kb prompt"},
        {"prompt": "just this source"},
    )
    assert config.mode == "summarize", "an override that sets one key keeps the rest"
    assert config.prompt == "just this source"
    assert config.redact is True


def test_an_unknown_mode_falls_back_rather_than_raising() -> None:
    """Read on the ingest path: refusing a document because a stored config has
    drifted would strand it with no way for the user to see why."""
    assert prep_config_from({"mode": "translate"}).mode == "none"
    assert prep_config_from({"output": "sideways"}).output == "replace"


def test_the_fingerprint_covers_every_field() -> None:
    """Each one changes what the stored chunks are — the prompt as much as the
    mode — so an edit to any of them must force a re-embed."""
    payload = PrepConfig(redact=True, mode="summarize", prompt="p").fingerprint_payload()
    assert set(payload) == {"redact", "mode", "profile", "prompt", "output", "script"}


def test_counts_are_read_off_the_detector_s_own_tokens() -> None:
    assert count_redactions("a [REDACTED:email] b [REDACTED:email] c [REDACTED:card]") == {
        "email": 2,
        "card": 1,
    }
    assert count_redactions("nothing here") == {}


async def test_the_redactor_tallies_across_a_whole_document() -> None:
    redact = _redactor()
    assert await redact("mail a@b.com") == "mail [REDACTED:email]"
    await redact("card 4242 and a@b.com")
    assert redact.counts == {"email": 2, "card": 1}
    assert redact.total == 3
    assert redact.summary() == "1 card, 2 email"


async def test_metadata_values_are_redacted_and_keys_are_not() -> None:
    """A field map can pull an email into a filterable attribute. Keys are a
    schema, not data — redacting one would stop the filter that reads it from
    matching anything."""
    redact = _redactor()
    out = await redact_metadata({"contact_a@b.com": "a@b.com", "count": 3, "ok": True}, redact)
    assert out == {"contact_a@b.com": "[REDACTED:email]", "count": 3, "ok": True}
    assert redact.counts == {"email": 1}


async def test_blocks_keep_their_structure_through_redaction() -> None:
    """Redacting a joined string would cost the heading path every chunk
    carries; the block is what chunking reads."""

    @dataclass
    class _Block:
        text: str
        headings_path: list[str]
        page: int | None = None

    blocks = [_Block(text="write to a@b.com", headings_path=["Support"], page=2)]
    out = await redact_blocks(blocks, _redactor())
    assert out[0].text == "write to [REDACTED:email]"
    assert out[0].headings_path == ["Support"]
    assert out[0].page == 2
