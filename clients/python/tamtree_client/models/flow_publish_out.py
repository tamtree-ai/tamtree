from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.flow_publish_out_status import FlowPublishOutStatus

T = TypeVar("T", bound="FlowPublishOut")


@_attrs_define
class FlowPublishOut:
    """`POST /flows/{id}/publish` (P9.1): the candidate version staged and
    whether it went live inline (`published`) or is running its promotion
    gate (`pending_gate`).

        Attributes:
            status (FlowPublishOutStatus):
            version (int):
    """

    status: FlowPublishOutStatus
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        status = self.status.value

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "status": status,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        status = FlowPublishOutStatus(d.pop("status"))

        version = d.pop("version")

        flow_publish_out = cls(
            status=status,
            version=version,
        )

        flow_publish_out.additional_properties = d
        return flow_publish_out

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
