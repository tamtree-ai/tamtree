from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define

if TYPE_CHECKING:
    from ..models.http_operation_spec import HttpOperationSpec


T = TypeVar("T", bound="LoadOptionsSpec")


@_attrs_define
class LoadOptionsSpec:
    """A dropdown populated by calling the vendor's own API (D-H4).

    The declarative answer to "pick a Slack channel", "list my projects". Before
    this, dynamic options existed only as `load_options_method` — a *string* naming
    a loader compiled into the frontend bundle — so no third-party extension in
    either tier could ever have one, and the fallback was a text field labelled
    "Channel ID". That is the difference between a connector and a form.

    Both mechanisms stay, and they are for different things: the registry is
    right for first-party lookups against Tamtree's own API, this is right for
    third-party lookups against the vendor's. See `ParamField.load_options`.

        Attributes:
            label_key (str):
            operation (HttpOperationSpec): Declarative connector operation (WS2/OC3, §17.3) — the implementation half
                of a declarative extension, interpreted by a generic core runtime.

                One spec, one runtime, consumed by declarative knowledge sources (G5) and
                declarative nodes (H6): the shape is deliberately family-agnostic, because a
                second near-identical executor per family is exactly the duplication the
                two-tier model exists to prevent.

                Every string field supports `{param.x}` / `{credential.y}` templating
                (`templating.py`), validated here at parse time so a malformed or unsafe spec
                is refused before anything executes.

                **Which namespaces are in scope is the embedding spec's call, not this one's.**
                An operation is family-agnostic, and `{item.x}` is meaningful only where there
                *is* an input item (a declarative node, §6.6 `per_item`). So this validator
                checks the templates are well *formed* against every known namespace, and each
                embedding spec re-walks the same strings with the namespaces it actually
                admits — `DeclarativeNodeSpec` allows `item` in its operation, and
                `KnowledgeSourceSpec` and `LoadOptionsSpec` refuse it. Both checks are parse
                time, so no spec that references an item it will never have can reach storage.
            value_key (str):
    """

    label_key: str
    operation: "HttpOperationSpec"
    value_key: str

    def to_dict(self) -> dict[str, Any]:
        label_key = self.label_key

        operation = self.operation.to_dict()

        value_key = self.value_key

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "label_key": label_key,
                "operation": operation,
                "value_key": value_key,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.http_operation_spec import HttpOperationSpec

        d = dict(src_dict)
        label_key = d.pop("label_key")

        operation = HttpOperationSpec.from_dict(d.pop("operation"))

        value_key = d.pop("value_key")

        load_options_spec = cls(
            label_key=label_key,
            operation=operation,
            value_key=value_key,
        )

        return load_options_spec
