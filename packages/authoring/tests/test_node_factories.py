"""B2 — typed node factories generated from installed NodeManifests.

- `nodes.<type>(...)` builds the right NodeSpec and compiles to the right
  NodeInstance;
- an undeclared param raises TypeError at author time (before compile);
- a factory exists for every node in the local registry (parametrized).
"""

import pytest
from tamtree_authoring import NodeNamespace, Pipeline, nodes
from tamtree_authoring.nodes import _short
from tamtree_kernel import PluginRegistry


@pytest.fixture(scope="module")
def registry() -> PluginRegistry:
    reg = PluginRegistry()
    reg.discover()
    return reg


def test_factory_builds_correct_nodespec() -> None:
    spec = nodes.slack_post_message(channel="#alerts", text="hi")
    assert spec.type == "tamtree.slack_post_message"
    assert spec.params == {"channel": "#alerts", "text": "hi"}


def test_factory_compiles_to_correct_node_instance() -> None:
    flow = Pipeline("greet")
    trigger = flow.add(nodes.manual_trigger(name="start"))
    setter = flow.add(nodes.set(name="greet", fields={"greeting": "hello"}))
    trigger >> setter
    definition = flow.compile()
    node_types = {n.id: n.type for n in definition.nodes}
    assert node_types == {"start": "tamtree.manual_trigger", "greet": "tamtree.set"}


def test_undeclared_param_raises_before_compile() -> None:
    with pytest.raises(TypeError, match="has no param"):
        nodes.slack_post_message(channel="#alerts", text="hi", nonsense=1)


def test_keyword_named_node_gets_trailing_underscore() -> None:
    spec = nodes.if_(condition="{{ true }}")
    assert spec.type == "tamtree.if"


def test_lookup_by_full_type() -> None:
    assert nodes["tamtree.if"].type == "tamtree.if"


def test_unknown_short_name_raises_attribute_error() -> None:
    with pytest.raises(AttributeError, match="short name"):
        nodes.no_such_node  # noqa: B018


def test_passthrough_credentials_and_settings() -> None:
    spec = nodes.slack_post_message(
        channel="#a",
        text="b",
        credentials={"slack_api": "notifications"},
        settings={"retry_on_fail": True},
    )
    assert spec.credentials == {"slack_api": "notifications"}
    assert spec.settings == {"retry_on_fail": True}


def test_every_registry_node_has_a_factory(registry: PluginRegistry) -> None:
    namespace = NodeNamespace(registry)
    for node_type in registry.nodes():
        factory = namespace[node_type]
        assert factory.type == node_type
        # a factory with no params still builds a spec; unknown params are rejected
        assert factory(name="x").type == node_type
        with pytest.raises(TypeError):
            factory(definitely_not_a_declared_param=1)
        # short-name access resolves unless the short name is ambiguous
        short = _short(node_type)
        if len(namespace._by_short[short]) == 1:
            assert getattr(namespace, short).type == node_type
