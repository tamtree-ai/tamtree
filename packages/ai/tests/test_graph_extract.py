"""P10.1 graph extraction: what a model's answer is allowed to become.

The property every test here circles is the one the phase file states outright —
**a graph step never costs the caller a document.** By the time extraction runs
the chunks are embedded and searchable, so a malformed reply, a hallucinated
edge or a dead provider may cost entities and nothing else.
"""

from typing import Any
from unittest.mock import patch

import pytest
from tamtree_ai.graph_extract import (
    ENTITY_TYPES,
    canonical_name,
    extract_graph,
)

_CHAT_PROFILE: dict[str, Any] = {
    "id": "11111111-1111-1111-1111-111111111111",
    "name": "chat",
    "provider": "openai",
    "model": "gpt-test",
    "params": {},
    "api_key": "sk-test",
}
_FAKE_PROFILE: dict[str, Any] = {**_CHAT_PROFILE, "name": "fake", "provider": "fake"}

_GOOD = (
    '{"entities": ['
    '{"passage": 1, "name": "Acme", "type": "org", "description": "the supplier"},'
    '{"passage": 2, "name": "Widget", "type": "product", "description": ""}],'
    ' "relations": [{"source": "Acme", "target": "Widget", "label": "makes"}]}'
)


# -- canonicalization ----------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Acme", "acme"),
        ("  ACME  ", "acme"),
        ("Acme   Corp", "acme corp"),
        ("acme\ncorp", "acme corp"),
    ],
)
def test_canonicalization_folds_case_and_whitespace(name: str, expected: str) -> None:
    assert canonical_name(name) == expected


def test_canonicalization_keeps_punctuation_and_accents() -> None:
    """Deliberate: folding those merges entities that are genuinely different,
    and a graph that quietly merges two things is much harder to unpick than one
    that shows both."""
    assert canonical_name("Acme, Inc.") == "acme, inc."
    assert canonical_name("Café") == "café"


# -- a well-formed answer ------------------------------------------------------


async def test_entities_and_relations_come_back_attributed_to_their_passage() -> None:
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(_GOOD)
        result = await extract_graph(_CHAT_PROFILE, ["about acme", "about widget"])

    assert [(e.name, e.type, e.index) for e in result.entities] == [
        ("Acme", "org", 0),
        ("Widget", "product", 1),
    ]
    assert [(r.source, r.target, r.label) for r in result.relations] == [
        ("acme", "widget", "makes")
    ]
    assert result.warning == ""


async def test_a_fenced_block_is_still_a_usable_answer() -> None:
    """Models fence JSON unprompted; refusing a correct answer over its wrapper
    would be a failure we wrote ourselves."""
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(f"```json\n{_GOOD}\n```")
        result = await extract_graph(_CHAT_PROFILE, ["a", "b"])
    assert len(result.entities) == 2


async def test_token_counts_come_back_for_the_ledger() -> None:
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(
            _GOOD, prompt_tokens=120, completion_tokens=30
        )
        result = await extract_graph(_CHAT_PROFILE, ["a", "b"])
    assert (result.prompt_tokens, result.completion_tokens) == (120, 30)


# -- the vocabulary ------------------------------------------------------------


async def test_a_type_outside_the_vocabulary_becomes_other() -> None:
    """The entity is real; only its label was unhelpful. Dropping it would lose
    a node over a word."""
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(
            '{"entities": [{"passage": 1, "name": "Acme", "type": "ORGANISATION"}]}'
        )
        result = await extract_graph(_CHAT_PROFILE, ["only one"])
    assert [e.type for e in result.entities] == ["other"]
    assert set(ENTITY_TYPES) >= {e.type for e in result.entities}


# -- attribution ---------------------------------------------------------------


async def test_a_missing_passage_number_is_fine_when_there_is_only_one() -> None:
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(
            '{"entities": [{"name": "Acme", "type": "org"}]}'
        )
        result = await extract_graph(_CHAT_PROFILE, ["only one passage"])
    assert [e.index for e in result.entities] == [0]


@pytest.mark.parametrize("passage", ["null", "0", "9", '"two"'])
async def test_an_unattributable_entity_is_dropped_from_a_batch(passage: str) -> None:
    """An entity that cannot be attached to a chunk can never be reached by
    expansion, so keeping it would grow the table without answering anything."""
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(
            f'{{"entities": [{{"passage": {passage}, "name": "Acme", "type": "org"}}]}}'
        )
        result = await extract_graph(_CHAT_PROFILE, ["one", "two"])
    assert result.entities == []


# -- what a model is not allowed to do -----------------------------------------


@pytest.mark.parametrize(
    "relation",
    [
        '{"source": "Acme", "label": "makes"}',
        '{"source": "Acme", "target": "Acme", "label": "is"}',
        '{"source": "Acme", "target": "Widget"}',
    ],
)
async def test_a_malformed_or_self_referential_relation_is_dropped(relation: str) -> None:
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(
            f'{{"entities": [], "relations": [{relation}]}}'
        )
        result = await extract_graph(_CHAT_PROFILE, ["only one"])
    assert result.relations == []


async def test_a_malformed_entity_does_not_take_the_good_ones_with_it() -> None:
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(
            '{"entities": ["just a string", {"passage": 1, "name": "", "type": "org"},'
            ' {"passage": 1, "name": "Acme", "type": "org"}]}'
        )
        result = await extract_graph(_CHAT_PROFILE, ["only one"])
    assert [e.name for e in result.entities] == ["Acme"]


# -- failure posture -----------------------------------------------------------


@pytest.mark.parametrize("content", ["not json at all", "", "[1, 2, 3]"])
async def test_an_unusable_answer_warns_and_contributes_nothing(content: str) -> None:
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion(content)
        result = await extract_graph(_CHAT_PROFILE, ["only one"])
    assert result.entities == []
    assert result.warning != ""


async def test_a_provider_error_warns_rather_than_raising() -> None:
    with patch("tamtree_ai.graph_extract.build_router", side_effect=RuntimeError("boom")):
        result = await extract_graph(_CHAT_PROFILE, ["only one"])
    assert result.entities == []
    assert result.warning != ""


async def test_an_honest_empty_extraction_is_not_a_warning() -> None:
    """A document that names nothing has no entities. Saying so every sync would
    train people to ignore the field."""
    with patch("tamtree_ai.graph_extract.build_router") as router:
        router.return_value.acompletion = _completion('{"entities": [], "relations": []}')
        result = await extract_graph(_CHAT_PROFILE, ["only one"])
    assert result.entities == []
    assert result.warning == ""


async def test_blank_passages_never_reach_the_model() -> None:
    with patch("tamtree_ai.graph_extract.build_router") as router:
        result = await extract_graph(_CHAT_PROFILE, ["", "   "])
    assert result.entities == []
    router.assert_not_called()


# -- offline determinism (§13) -------------------------------------------------


async def test_the_fake_profile_extracts_without_a_network() -> None:
    result = await extract_graph(_FAKE_PROFILE, ["Acme sells widgets", "Widget is blue"])
    assert [e.name for e in result.entities] == ["Acme", "Widget"]
    assert [e.index for e in result.entities] == [0, 1]
    # Canonical endpoints, like the real parser's — a fake that broke that
    # contract would let a resolution bug pass every offline test.
    assert [(r.source, r.target) for r in result.relations] == [("acme", "widget")]


def _completion(content: str, *, prompt_tokens: int = 0, completion_tokens: int = 0) -> Any:
    async def _call(**_: Any) -> Any:
        from types import SimpleNamespace

        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
            usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
        )

    return _call
