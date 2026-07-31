from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="TraceLinkOut")


@_attrs_define
class TraceLinkOut:
    """A vendor's own page for one run's trace.

    Unlike the connector list, this is **viewer**-readable: it is attached to a
    run the caller can already open, and it carries neither a credential nor
    the OTLP endpoint — only the address of a page in a tool this workspace
    chose. Withholding it would make the feature useless to the people who read
    traces without making anything safer.

        Attributes:
            connector_id (str):
            name (str):
            preset (str):
            url (str):
    """

    connector_id: str
    name: str
    preset: str
    url: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        connector_id = self.connector_id

        name = self.name

        preset = self.preset

        url = self.url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "connector_id": connector_id,
                "name": name,
                "preset": preset,
                "url": url,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        connector_id = d.pop("connector_id")

        name = d.pop("name")

        preset = d.pop("preset")

        url = d.pop("url")

        trace_link_out = cls(
            connector_id=connector_id,
            name=name,
            preset=preset,
            url=url,
        )

        trace_link_out.additional_properties = d
        return trace_link_out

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
