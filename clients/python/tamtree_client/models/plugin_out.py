import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.plugin_out_status import PluginOutStatus
from ..types import UNSET, Unset

T = TypeVar("T", bound="PluginOut")


@_attrs_define
class PluginOut:
    """
    Attributes:
        enabled (bool):
        kinds (list[str]):
        name (str):
        node_count (int):
        version (str):
        error (Union[None, Unset, str]):
        status (Union[Unset, PluginOutStatus]):  Default: PluginOutStatus.LOADED.
        updated_at (Union[None, Unset, datetime.datetime]):
    """

    enabled: bool
    kinds: list[str]
    name: str
    node_count: int
    version: str
    error: Union[None, Unset, str] = UNSET
    status: Union[Unset, PluginOutStatus] = PluginOutStatus.LOADED
    updated_at: Union[None, Unset, datetime.datetime] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        enabled = self.enabled

        kinds = self.kinds

        name = self.name

        node_count = self.node_count

        version = self.version

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        status: Union[Unset, str] = UNSET
        if not isinstance(self.status, Unset):
            status = self.status.value

        updated_at: Union[None, Unset, str]
        if isinstance(self.updated_at, Unset):
            updated_at = UNSET
        elif isinstance(self.updated_at, datetime.datetime):
            updated_at = self.updated_at.isoformat()
        else:
            updated_at = self.updated_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "enabled": enabled,
                "kinds": kinds,
                "name": name,
                "node_count": node_count,
                "version": version,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if status is not UNSET:
            field_dict["status"] = status
        if updated_at is not UNSET:
            field_dict["updated_at"] = updated_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        enabled = d.pop("enabled")

        kinds = cast(list[str], d.pop("kinds"))

        name = d.pop("name")

        node_count = d.pop("node_count")

        version = d.pop("version")

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        _status = d.pop("status", UNSET)
        status: Union[Unset, PluginOutStatus]
        if isinstance(_status, Unset):
            status = UNSET
        else:
            status = PluginOutStatus(_status)

        def _parse_updated_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                updated_at_type_0 = isoparse(data)

                return updated_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        updated_at = _parse_updated_at(d.pop("updated_at", UNSET))

        plugin_out = cls(
            enabled=enabled,
            kinds=kinds,
            name=name,
            node_count=node_count,
            version=version,
            error=error,
            status=status,
            updated_at=updated_at,
        )

        plugin_out.additional_properties = d
        return plugin_out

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
