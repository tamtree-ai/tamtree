from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.preset_out_options_item import PresetOutOptionsItem


T = TypeVar("T", bound="PresetOut")


@_attrs_define
class PresetOut:
    """The add-connector form, described by the server so the UI ships no
    vendor knowledge of its own (OB2-D5 all the way to the browser).

        Attributes:
            credential_type (str):
            description (str):
            display_name (str):
            docs_url (str):
            endpoint_default (str):
            endpoint_editable (bool):
            has_trace_url (bool):
            options (list['PresetOutOptionsItem']):
            preset (str):
    """

    credential_type: str
    description: str
    display_name: str
    docs_url: str
    endpoint_default: str
    endpoint_editable: bool
    has_trace_url: bool
    options: list["PresetOutOptionsItem"]
    preset: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        credential_type = self.credential_type

        description = self.description

        display_name = self.display_name

        docs_url = self.docs_url

        endpoint_default = self.endpoint_default

        endpoint_editable = self.endpoint_editable

        has_trace_url = self.has_trace_url

        options = []
        for options_item_data in self.options:
            options_item = options_item_data.to_dict()
            options.append(options_item)

        preset = self.preset

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "credential_type": credential_type,
                "description": description,
                "display_name": display_name,
                "docs_url": docs_url,
                "endpoint_default": endpoint_default,
                "endpoint_editable": endpoint_editable,
                "has_trace_url": has_trace_url,
                "options": options,
                "preset": preset,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.preset_out_options_item import PresetOutOptionsItem

        d = dict(src_dict)
        credential_type = d.pop("credential_type")

        description = d.pop("description")

        display_name = d.pop("display_name")

        docs_url = d.pop("docs_url")

        endpoint_default = d.pop("endpoint_default")

        endpoint_editable = d.pop("endpoint_editable")

        has_trace_url = d.pop("has_trace_url")

        options = []
        _options = d.pop("options")
        for options_item_data in _options:
            options_item = PresetOutOptionsItem.from_dict(options_item_data)

            options.append(options_item)

        preset = d.pop("preset")

        preset_out = cls(
            credential_type=credential_type,
            description=description,
            display_name=display_name,
            docs_url=docs_url,
            endpoint_default=endpoint_default,
            endpoint_editable=endpoint_editable,
            has_trace_url=has_trace_url,
            options=options,
            preset=preset,
        )

        preset_out.additional_properties = d
        return preset_out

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
