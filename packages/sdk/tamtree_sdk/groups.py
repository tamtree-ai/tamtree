"""§17.8 standardized entry-point groups — the complete set; no ad-hoc groups."""

from typing import Final

GROUP_NODES: Final = "tamtree.nodes"
GROUP_TOOLS: Final = "tamtree.tools"
GROUP_GUARDRAILS: Final = "tamtree.guardrails"
GROUP_EVAL_JUDGES: Final = "tamtree.eval_judges"
GROUP_MEMORY_STORES: Final = "tamtree.memory_stores"
GROUP_SKILL_SOURCES: Final = "tamtree.skill_sources"
GROUP_KNOWLEDGE_SOURCES: Final = "tamtree.knowledge_sources"
GROUP_VECTOR_STORES: Final = "tamtree.vector_stores"
GROUP_CREDENTIAL_PROVIDERS: Final = "tamtree.credential_providers"
GROUP_MODEL_PROVIDERS: Final = "tamtree.model_providers"  # RESERVED — not implemented in v1 (D9)
GROUP_PLUGINS: Final = "tamtree.plugins"  # ee/ hook implementations (§17.7)

ENTRY_POINT_GROUPS: Final[frozenset[str]] = frozenset(
    {
        GROUP_NODES,
        GROUP_TOOLS,
        GROUP_GUARDRAILS,
        GROUP_EVAL_JUDGES,
        GROUP_MEMORY_STORES,
        GROUP_SKILL_SOURCES,
        GROUP_KNOWLEDGE_SOURCES,
        GROUP_VECTOR_STORES,
        GROUP_CREDENTIAL_PROVIDERS,
        GROUP_MODEL_PROVIDERS,
        GROUP_PLUGINS,
    }
)

RESERVED_ENTRY_POINT_GROUPS: Final[frozenset[str]] = frozenset({GROUP_MODEL_PROVIDERS})
