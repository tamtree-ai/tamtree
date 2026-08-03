"""P10.1 (D-K13) the model half of GraphRAG-lite — chunks in, a small graph out.

Here rather than in `packages/nodes` for the same reason `summarize_document` is:
this is a chat call through the LiteLLM router, and `packages/ai` is where model
calls live. Everything that follows — canonicalizing, upserting, garbage
collecting — is the server's, because it is SQL about tables the model layer has
never heard of.

**Conservative on failure, unlike the summarizer.** A summarize step decides what
gets indexed, so swallowing its error would silently index the wrong thing. A
graph is additive: the chunks are already embedded and searchable by the time
this runs, and a knowledge base with no graph answers questions exactly as it did
before P10 (BC1). So a malformed reply, a partial one, or a provider outage costs
the caller the entities from that batch and nothing else — which is what
`10-phase-10.md` asks for in as many words.

**Batched, and that is why the response shape carries a passage number.** The
phase file's `{entities: [...], relations: [...]}` assumes one chunk per call,
which at one call per chunk makes a 400-chunk document 400 chat calls. Several
passages per call is the whole cost story, and the moment there are several the
model has to say which passage an entity came from — otherwise every entity in a
batch links to every chunk in it, and P10.2's expansion degrades into "chunks
that happened to be embedded together". The number is the only addition; the two
top-level keys are the phase file's.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from tamtree_ai.models import FAKE_PROVIDER, ModelProfile, build_router

__all__ = [
    "ENTITY_TYPES",
    "GRAPH_BATCH_SIZE",
    "ExtractedEntity",
    "ExtractedRelation",
    "GraphExtraction",
    "canonical_name",
    "extract_graph",
]

logger = logging.getLogger(__name__)

#: The fixed vocabulary (D-K13). Small on purpose: a graph whose types are
#: whatever each call felt like naming cannot be coloured, filtered or reasoned
#: about, and "Acme is an ORGANISATION" versus "Acme is a company" is two nodes
#: where the user sees one thing. Anything outside it becomes `other` rather than
#: being dropped — the entity is still real, only its label was unhelpful.
ENTITY_TYPES = ("person", "org", "product", "concept", "place", "other")
_FALLBACK_TYPE = "other"

#: How many chunks one extraction call sees. Five keeps a call comfortably inside
#: any chat context at the snippet cap below while cutting the call count by the
#: same factor — the difference between a graph being worth enabling on a large
#: knowledge base and not.
GRAPH_BATCH_SIZE = 5

#: How much of a chunk the extractor reads. A chunk is ~800 tokens by default, so
#: this is rarely a truncation at all; it is a backstop against a whole-document
#: chunking strategy (`whole`) sending a book through five at a time.
_SNIPPET_CHARS = 4000

#: How many entities one call may contribute, and how long a name or description
#: may be. A model that answers a vague passage with sixty "concepts" produces a
#: graph nobody can read and a table nobody can GC cheaply; the caps make the
#: worst case bounded rather than trusting the prompt to be obeyed.
_MAX_ENTITIES_PER_CALL = 40
_MAX_RELATIONS_PER_CALL = 40
_MAX_NAME_LEN = 200
_MAX_DESCRIPTION_LEN = 500
_MAX_LABEL_LEN = 100

_EXTRACT_PROMPT = (
    "Extract the named things each passage is about, and how they relate."
    " Reply with JSON only, no prose, in exactly this shape:"
    ' {"entities": [{"passage": 1, "name": "Acme", "type": "org",'
    ' "description": "the supplier"}],'
    ' "relations": [{"source": "Acme", "target": "Widget", "label": "makes"}]}.'
    f" `type` must be one of: {', '.join(ENTITY_TYPES)}."
    " `passage` is the number of the passage the entity appears in."
    " Use relations only between entities you listed, naming them exactly as you"
    " named them there; `label` is a short verb phrase."
    " Extract only things that are actually named — return empty lists rather"
    " than inventing anything."
)


def canonical_name(name: str) -> str:
    """`lower(trim(name))` — the identity two mentions of one thing share.

    Deliberately no stemming, no punctuation stripping and no accent folding:
    every one of those merges pairs that are genuinely different ("Apple" the
    company survives, but so would a plural that means something else), and a
    graph that quietly merges two entities is harder to notice and much harder to
    unpick than one that shows both. Matches the column's own definition so a
    query can compute it either side.
    """
    return " ".join(name.strip().lower().split())


@dataclass(frozen=True)
class ExtractedEntity:
    name: str
    type: str
    description: str
    #: Index into the batch of texts this extraction was asked about — not the
    #: model's 1-based passage number, which is translated on the way in.
    index: int

    @property
    def canonical(self) -> str:
        return canonical_name(self.name)


@dataclass(frozen=True)
class ExtractedRelation:
    """A relation between two entities *by canonical name*.

    Names rather than ids because the model has no ids to give, and canonical
    because "Acme" in the relations list and "ACME" in the entities list are the
    same claim. The caller resolves both ends against the entities it actually
    stored and drops a relation whose endpoint is unknown — a model may not
    invent a node by mentioning it in an edge.
    """

    source: str
    target: str
    label: str


@dataclass(frozen=True)
class GraphExtraction:
    entities: list[ExtractedEntity] = field(default_factory=list)
    relations: list[ExtractedRelation] = field(default_factory=list)
    #: Tokens, for the usage ledger — 0 from a provider that reports none, which
    #: is why these are ints rather than None: the ledger sums them.
    prompt_tokens: int = 0
    completion_tokens: int = 0
    #: Set when a batch produced nothing usable and the caller should say so.
    #: Empty on success *and* on an honest empty extraction, which are different
    #: from a failure and must not read as one.
    warning: str = ""


async def extract_graph(
    profile: dict[str, Any] | ModelProfile, texts: list[str]
) -> GraphExtraction:
    """One chat call over `texts`, returning the entities and relations in them.

    `texts` is a batch of chunks (see `GRAPH_BATCH_SIZE`); each returned entity
    carries the `index` into it that it came from.
    """
    resolved = (
        profile if isinstance(profile, ModelProfile) else ModelProfile.model_validate(profile)
    )
    passages = [text[:_SNIPPET_CHARS] for text in texts]
    if not any(passage.strip() for passage in passages):
        return GraphExtraction()

    if resolved.provider == FAKE_PROVIDER:
        return _fake_extraction(passages)

    numbered = "\n\n".join(
        f"Passage {index + 1}:\n{passage}" for index, passage in enumerate(passages)
    )
    try:
        router = build_router([resolved])
        response = await router.acompletion(
            model=resolved.name,
            messages=[
                {"role": "system", "content": _EXTRACT_PROMPT},
                {"role": "user", "content": numbered},
            ],
        )
        content = str(response.choices[0].message.content or "")
    except Exception:
        logger.warning(
            "graph extraction call failed; this batch contributes nothing", exc_info=True
        )
        return GraphExtraction(warning="a model call failed")

    usage = getattr(response, "usage", None)
    prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
    payload = _parse_payload(content)
    if payload is None:
        logger.warning("graph extraction returned no usable JSON; skipping this batch")
        return GraphExtraction(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            warning="the model replied with something that wasn't the graph JSON",
        )
    return GraphExtraction(
        entities=_entities_from(payload, count=len(passages)),
        relations=_relations_from(payload),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )


def _fake_extraction(passages: list[str]) -> GraphExtraction:
    """§13 offline determinism, and observably an extraction rather than a stub.

    Each non-empty passage yields one entity named after its first word, and
    consecutive passages are related — enough shape for a test to assert on
    canonicalization, dedupe across batches and one-hop expansion without a
    network, and impossible to mistake for a real model's output.
    """
    entities: list[ExtractedEntity] = []
    for index, passage in enumerate(passages):
        words = passage.split()
        if not words:
            continue
        entities.append(
            ExtractedEntity(
                name=words[0].strip(".,:;!?\"'"),
                type=ENTITY_TYPES[index % len(ENTITY_TYPES)],
                description=f"mentioned in passage {index + 1}",
                index=index,
            )
        )
    # Canonical, like the real parser's — `ExtractedRelation`'s endpoints are
    # canonical by contract, and a fake that broke it would let a resolution bug
    # pass every offline test and fail against a live model.
    relations = [
        ExtractedRelation(
            source=entities[i].canonical,
            target=entities[i + 1].canonical,
            label="appears with",
        )
        for i in range(len(entities) - 1)
    ]
    return GraphExtraction(entities=entities, relations=relations)


def _parse_payload(content: str) -> dict[str, Any] | None:
    """The reply as an object, tolerating a fenced block. `None` when unusable.

    The same tolerance `_parse_scores` grants a re-ranker, and for the same
    reason: models fence JSON unprompted, and refusing a correct answer over its
    wrapper is a failure we would have written ourselves.
    """
    text = content.strip()
    fence = re.search(r"```(?:json)?\s*(.+?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        parsed = json.loads(text)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _entities_from(payload: dict[str, Any], *, count: int) -> list[ExtractedEntity]:
    """The `entities` array, cleaned. A malformed member is dropped, never fatal.

    An entity whose `passage` is missing or out of range is attributed to the
    only passage when there was only one, and dropped otherwise — an entity that
    cannot be attached to a chunk cannot be reached by expansion, so keeping it
    would grow the table without ever answering anything.
    """
    raw = payload.get("entities")
    if not isinstance(raw, list):
        return []
    entities: list[ExtractedEntity] = []
    for member in raw[:_MAX_ENTITIES_PER_CALL]:
        if not isinstance(member, dict):
            continue
        name = str(member.get("name") or "").strip()[:_MAX_NAME_LEN]
        if not name:
            continue
        index = _passage_index(member.get("passage"), count=count)
        if index is None:
            continue
        kind = str(member.get("type") or "").strip().lower()
        entities.append(
            ExtractedEntity(
                name=name,
                type=kind if kind in ENTITY_TYPES else _FALLBACK_TYPE,
                description=str(member.get("description") or "").strip()[:_MAX_DESCRIPTION_LEN],
                index=index,
            )
        )
    return entities


def _passage_index(value: Any, *, count: int) -> int | None:
    if count == 1:
        # One passage in the batch: the number carries no information, so a model
        # that omitted it (or wrote 0, or wrote 7) still gets its entity placed.
        return 0
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number - 1 if 1 <= number <= count else None


def _relations_from(payload: dict[str, Any]) -> list[ExtractedRelation]:
    raw = payload.get("relations")
    if not isinstance(raw, list):
        return []
    relations: list[ExtractedRelation] = []
    for member in raw[:_MAX_RELATIONS_PER_CALL]:
        if not isinstance(member, dict):
            continue
        source = canonical_name(str(member.get("source") or ""))
        target = canonical_name(str(member.get("target") or ""))
        label = str(member.get("label") or "").strip()[:_MAX_LABEL_LEN]
        # A self-edge says nothing and renders as a loop nobody asked for; a
        # relation missing an end or a label is not a relation at all.
        if not source or not target or not label or source == target:
            continue
        relations.append(ExtractedRelation(source=source, target=target, label=label))
    return relations
