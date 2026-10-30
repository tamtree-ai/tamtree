from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.flow_draft_out_definition_type_0 import FlowDraftOutDefinitionType0
    from ..models.flow_out import FlowOut


T = TypeVar("T", bound="FlowDraftOut")


@_attrs_define
class FlowDraftOut:
    """A flow's draft as an editor sees it: the definition, the draft revision
    it is at (send it back as `base_revision_id`), and the live version.

        Attributes:
            active_version (Union[None, int]):
            definition (Union['FlowDraftOutDefinitionType0', None]):
            flow (FlowOut):
            revision_id (Union[None, str]):
    """

    active_version: Union[None, int]
    definition: Union["FlowDraftOutDefinitionType0", None]
    flow: "FlowOut"
    revision_id: Union[None, str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.flow_draft_out_definition_type_0 import FlowDraftOutDefinitionType0

        active_version: Union[None, int]
        active_version = self.active_version

        definition: Union[None, dict[str, Any]]
        if isinstance(self.definition, FlowDraftOutDefinitionType0):
            definition = self.definition.to_dict()
        else:
            definition = self.definition

        flow = self.flow.to_dict()

        revision_id: Union[None, str]
        revision_id = self.revision_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "active_version": active_version,
                "definition": definition,
                "flow": flow,
                "revision_id": revision_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_draft_out_definition_type_0 import FlowDraftOutDefinitionType0
        from ..models.flow_out import FlowOut

        d = dict(src_dict)

        def _parse_active_version(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        active_version = _parse_active_version(d.pop("active_version"))

        def _parse_definition(data: object) -> Union["FlowDraftOutDefinitionType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                definition_type_0 = FlowDraftOutDefinitionType0.from_dict(data)

                return definition_type_0
            except:  # noqa: E722
                pass
            return cast(Union["FlowDraftOutDefinitionType0", None], data)

        definition = _parse_definition(d.pop("definition"))

        flow = FlowOut.from_dict(d.pop("flow"))

        def _parse_revision_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        revision_id = _parse_revision_id(d.pop("revision_id"))

        flow_draft_out = cls(
            active_version=active_version,
            definition=definition,
            flow=flow,
            revision_id=revision_id,
        )

        flow_draft_out.additional_properties = d
        return flow_draft_out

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
