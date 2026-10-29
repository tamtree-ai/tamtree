from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="KeyCreate")


@_attrs_define
class KeyCreate:
    """
    Attributes:
        name (str):
        daily_quota (Union[None, Unset, int]):
        expires_in_days (Union[None, Unset, int]):
        max_concurrency (Union[None, Unset, int]):
        mcp_flow_tools (Union[Unset, bool]):  Default: True.
        rate_limit_rpm (Union[None, Unset, int]):
        scopes (Union[Unset, list[str]]):
    """

    name: str
    daily_quota: Union[None, Unset, int] = UNSET
    expires_in_days: Union[None, Unset, int] = UNSET
    max_concurrency: Union[None, Unset, int] = UNSET
    mcp_flow_tools: Union[Unset, bool] = True
    rate_limit_rpm: Union[None, Unset, int] = UNSET
    scopes: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        daily_quota: Union[None, Unset, int]
        if isinstance(self.daily_quota, Unset):
            daily_quota = UNSET
        else:
            daily_quota = self.daily_quota

        expires_in_days: Union[None, Unset, int]
        if isinstance(self.expires_in_days, Unset):
            expires_in_days = UNSET
        else:
            expires_in_days = self.expires_in_days

        max_concurrency: Union[None, Unset, int]
        if isinstance(self.max_concurrency, Unset):
            max_concurrency = UNSET
        else:
            max_concurrency = self.max_concurrency

        mcp_flow_tools = self.mcp_flow_tools

        rate_limit_rpm: Union[None, Unset, int]
        if isinstance(self.rate_limit_rpm, Unset):
            rate_limit_rpm = UNSET
        else:
            rate_limit_rpm = self.rate_limit_rpm

        scopes: Union[Unset, list[str]] = UNSET
        if not isinstance(self.scopes, Unset):
            scopes = self.scopes

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
            }
        )
        if daily_quota is not UNSET:
            field_dict["daily_quota"] = daily_quota
        if expires_in_days is not UNSET:
            field_dict["expires_in_days"] = expires_in_days
        if max_concurrency is not UNSET:
            field_dict["max_concurrency"] = max_concurrency
        if mcp_flow_tools is not UNSET:
            field_dict["mcp_flow_tools"] = mcp_flow_tools
        if rate_limit_rpm is not UNSET:
            field_dict["rate_limit_rpm"] = rate_limit_rpm
        if scopes is not UNSET:
            field_dict["scopes"] = scopes

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        def _parse_daily_quota(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        daily_quota = _parse_daily_quota(d.pop("daily_quota", UNSET))

        def _parse_expires_in_days(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        expires_in_days = _parse_expires_in_days(d.pop("expires_in_days", UNSET))

        def _parse_max_concurrency(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        max_concurrency = _parse_max_concurrency(d.pop("max_concurrency", UNSET))

        mcp_flow_tools = d.pop("mcp_flow_tools", UNSET)

        def _parse_rate_limit_rpm(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        rate_limit_rpm = _parse_rate_limit_rpm(d.pop("rate_limit_rpm", UNSET))

        scopes = cast(list[str], d.pop("scopes", UNSET))

        key_create = cls(
            name=name,
            daily_quota=daily_quota,
            expires_in_days=expires_in_days,
            max_concurrency=max_concurrency,
            mcp_flow_tools=mcp_flow_tools,
            rate_limit_rpm=rate_limit_rpm,
            scopes=scopes,
        )

        key_create.additional_properties = d
        return key_create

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
