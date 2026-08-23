from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.run_definition_out_source import RunDefinitionOutSource

if TYPE_CHECKING:
    from ..models.flow_definition import FlowDefinition


T = TypeVar("T", bound="RunDefinitionOut")


@_attrs_define
class RunDefinitionOut:
    """**The workflow this run actually executed**, whatever it was published as.

    Two things can be true of a run: it came from an immutable `flow_versions`
    row (`flow_version > 0`), or it was a draft test-run whose definition was
    snapshotted into the object store at launch and recorded as `runs.input_ref`
    (`flow_version = 0` — see this module's docstring). Both are frozen records
    of what ran; only the first had a route.

    That gap was visible in the product. `/runs/:id` draws its run map from the
    version that ran, so it withheld the map for every draft test-run — the
    commonest kind of run there is while a workflow is being built — and the
    page said why only in a widget at the bottom of the details fold. The reader
    saw a section quietly change shape with nothing accounting for it.

    `source` is part of the contract rather than an implementation note: a
    caller that falls back to the live draft (as the frontend did for every
    draft run) is showing a workflow that may have been edited since, and it can
    only say so honestly if the server tells it which of the three it got.

        Attributes:
            definition (FlowDefinition):
            flow_version (int):
            source (RunDefinitionOutSource):
    """

    definition: "FlowDefinition"
    flow_version: int
    source: RunDefinitionOutSource
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        definition = self.definition.to_dict()

        flow_version = self.flow_version

        source = self.source.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "definition": definition,
                "flow_version": flow_version,
                "source": source,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_definition import FlowDefinition

        d = dict(src_dict)
        definition = FlowDefinition.from_dict(d.pop("definition"))

        flow_version = d.pop("flow_version")

        source = RunDefinitionOutSource(d.pop("source"))

        run_definition_out = cls(
            definition=definition,
            flow_version=flow_version,
            source=source,
        )

        run_definition_out.additional_properties = d
        return run_definition_out

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
