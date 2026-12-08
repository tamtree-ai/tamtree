from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DigestOptionOut")


@_attrs_define
class DigestOptionOut:
    """
    Attributes:
        digest_name (str):
        flow_id (str):
        flow_name (str):
    """

    digest_name: str
    flow_id: str
    flow_name: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        digest_name = self.digest_name

        flow_id = self.flow_id

        flow_name = self.flow_name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "digest_name": digest_name,
                "flow_id": flow_id,
                "flow_name": flow_name,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        digest_name = d.pop("digest_name")

        flow_id = d.pop("flow_id")

        flow_name = d.pop("flow_name")

        digest_option_out = cls(
            digest_name=digest_name,
            flow_id=flow_id,
            flow_name=flow_name,
        )

        digest_option_out.additional_properties = d
        return digest_option_out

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
