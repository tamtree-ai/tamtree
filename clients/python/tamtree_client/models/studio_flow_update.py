from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.flow_definition import FlowDefinition


T = TypeVar("T", bound="StudioFlowUpdate")


@_attrs_define
class StudioFlowUpdate:
    """
    Attributes:
        base_revision_id (Union[None, Unset, str]):
        definition (Union['FlowDefinition', None, Unset]):
        description (Union[None, Unset, str]):
        name (Union[None, Unset, str]):
        override_managed (Union[Unset, bool]):  Default: False.
    """

    base_revision_id: Union[None, Unset, str] = UNSET
    definition: Union["FlowDefinition", None, Unset] = UNSET
    description: Union[None, Unset, str] = UNSET
    name: Union[None, Unset, str] = UNSET
    override_managed: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.flow_definition import FlowDefinition

        base_revision_id: Union[None, Unset, str]
        if isinstance(self.base_revision_id, Unset):
            base_revision_id = UNSET
        else:
            base_revision_id = self.base_revision_id

        definition: Union[None, Unset, dict[str, Any]]
        if isinstance(self.definition, Unset):
            definition = UNSET
        elif isinstance(self.definition, FlowDefinition):
            definition = self.definition.to_dict()
        else:
            definition = self.definition

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        override_managed = self.override_managed

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if base_revision_id is not UNSET:
            field_dict["base_revision_id"] = base_revision_id
        if definition is not UNSET:
            field_dict["definition"] = definition
        if description is not UNSET:
            field_dict["description"] = description
        if name is not UNSET:
            field_dict["name"] = name
        if override_managed is not UNSET:
            field_dict["override_managed"] = override_managed

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_definition import FlowDefinition

        d = dict(src_dict)

        def _parse_base_revision_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        base_revision_id = _parse_base_revision_id(d.pop("base_revision_id", UNSET))

        def _parse_definition(data: object) -> Union["FlowDefinition", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                definition_type_0 = FlowDefinition.from_dict(data)

                return definition_type_0
            except:  # noqa: E722
                pass
            return cast(Union["FlowDefinition", None, Unset], data)

        definition = _parse_definition(d.pop("definition", UNSET))

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        override_managed = d.pop("override_managed", UNSET)

        studio_flow_update = cls(
            base_revision_id=base_revision_id,
            definition=definition,
            description=description,
            name=name,
            override_managed=override_managed,
        )

        studio_flow_update.additional_properties = d
        return studio_flow_update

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
