from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SourceOut")


@_attrs_define
class SourceOut:
    """`metadata.source` as the wizard shows it (W1.2).

    Attributes:
        content_sha (str):
        flow_id (str):
        instance (Union[None, str]):
        version (Union[None, int]):
    """

    content_sha: str
    flow_id: str
    instance: Union[None, str]
    version: Union[None, int]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_sha = self.content_sha

        flow_id = self.flow_id

        instance: Union[None, str]
        instance = self.instance

        version: Union[None, int]
        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content_sha": content_sha,
                "flow_id": flow_id,
                "instance": instance,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        content_sha = d.pop("content_sha")

        flow_id = d.pop("flow_id")

        def _parse_instance(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        instance = _parse_instance(d.pop("instance"))

        def _parse_version(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        version = _parse_version(d.pop("version"))

        source_out = cls(
            content_sha=content_sha,
            flow_id=flow_id,
            instance=instance,
            version=version,
        )

        source_out.additional_properties = d
        return source_out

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
