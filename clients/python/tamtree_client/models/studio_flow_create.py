from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.studio_flow_create_flow_type import StudioFlowCreateFlowType
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.flow_definition import FlowDefinition


T = TypeVar("T", bound="StudioFlowCreate")


@_attrs_define
class StudioFlowCreate:
    """
    Attributes:
        definition (FlowDefinition):
        name (str):
        description (Union[None, Unset, str]):
        flow_type (Union[Unset, StudioFlowCreateFlowType]):  Default: StudioFlowCreateFlowType.PIPELINE.
        folder_id (Union[None, Unset, str]):
    """

    definition: "FlowDefinition"
    name: str
    description: Union[None, Unset, str] = UNSET
    flow_type: Union[Unset, StudioFlowCreateFlowType] = StudioFlowCreateFlowType.PIPELINE
    folder_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        definition = self.definition.to_dict()

        name = self.name

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        flow_type: Union[Unset, str] = UNSET
        if not isinstance(self.flow_type, Unset):
            flow_type = self.flow_type.value

        folder_id: Union[None, Unset, str]
        if isinstance(self.folder_id, Unset):
            folder_id = UNSET
        else:
            folder_id = self.folder_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "definition": definition,
                "name": name,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description
        if flow_type is not UNSET:
            field_dict["flow_type"] = flow_type
        if folder_id is not UNSET:
            field_dict["folder_id"] = folder_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_definition import FlowDefinition

        d = dict(src_dict)
        definition = FlowDefinition.from_dict(d.pop("definition"))

        name = d.pop("name")

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        _flow_type = d.pop("flow_type", UNSET)
        flow_type: Union[Unset, StudioFlowCreateFlowType]
        if isinstance(_flow_type, Unset):
            flow_type = UNSET
        else:
            flow_type = StudioFlowCreateFlowType(_flow_type)

        def _parse_folder_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        folder_id = _parse_folder_id(d.pop("folder_id", UNSET))

        studio_flow_create = cls(
            definition=definition,
            name=name,
            description=description,
            flow_type=flow_type,
            folder_id=folder_id,
        )

        studio_flow_create.additional_properties = d
        return studio_flow_create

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
