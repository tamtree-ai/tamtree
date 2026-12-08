import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="KeyCreated")


@_attrs_define
class KeyCreated:
    """
    Attributes:
        created_at (datetime.datetime):
        id (str):
        key (str):
        last_used_at (Union[None, datetime.datetime]):
        name (str):
        prefix (str):
        revoked_at (Union[None, datetime.datetime]):
        scopes (list[str]):
        created_by (Union[None, Unset, str]):
        daily_quota (Union[None, Unset, int]):
        expires_at (Union[None, Unset, datetime.datetime]):
        max_concurrency (Union[None, Unset, int]):
        mcp_flow_tools (Union[Unset, bool]): Deprecated: always false. Per-flow MCP tools were removed; use flows_run.
            Default: False.
        rate_limit_rpm (Union[None, Unset, int]):
    """

    created_at: datetime.datetime
    id: str
    key: str
    last_used_at: Union[None, datetime.datetime]
    name: str
    prefix: str
    revoked_at: Union[None, datetime.datetime]
    scopes: list[str]
    created_by: Union[None, Unset, str] = UNSET
    daily_quota: Union[None, Unset, int] = UNSET
    expires_at: Union[None, Unset, datetime.datetime] = UNSET
    max_concurrency: Union[None, Unset, int] = UNSET
    mcp_flow_tools: Union[Unset, bool] = False
    rate_limit_rpm: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        id = self.id

        key = self.key

        last_used_at: Union[None, str]
        if isinstance(self.last_used_at, datetime.datetime):
            last_used_at = self.last_used_at.isoformat()
        else:
            last_used_at = self.last_used_at

        name = self.name

        prefix = self.prefix

        revoked_at: Union[None, str]
        if isinstance(self.revoked_at, datetime.datetime):
            revoked_at = self.revoked_at.isoformat()
        else:
            revoked_at = self.revoked_at

        scopes = self.scopes

        created_by: Union[None, Unset, str]
        if isinstance(self.created_by, Unset):
            created_by = UNSET
        else:
            created_by = self.created_by

        daily_quota: Union[None, Unset, int]
        if isinstance(self.daily_quota, Unset):
            daily_quota = UNSET
        else:
            daily_quota = self.daily_quota

        expires_at: Union[None, Unset, str]
        if isinstance(self.expires_at, Unset):
            expires_at = UNSET
        elif isinstance(self.expires_at, datetime.datetime):
            expires_at = self.expires_at.isoformat()
        else:
            expires_at = self.expires_at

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

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "id": id,
                "key": key,
                "last_used_at": last_used_at,
                "name": name,
                "prefix": prefix,
                "revoked_at": revoked_at,
                "scopes": scopes,
            }
        )
        if created_by is not UNSET:
            field_dict["created_by"] = created_by
        if daily_quota is not UNSET:
            field_dict["daily_quota"] = daily_quota
        if expires_at is not UNSET:
            field_dict["expires_at"] = expires_at
        if max_concurrency is not UNSET:
            field_dict["max_concurrency"] = max_concurrency
        if mcp_flow_tools is not UNSET:
            field_dict["mcp_flow_tools"] = mcp_flow_tools
        if rate_limit_rpm is not UNSET:
            field_dict["rate_limit_rpm"] = rate_limit_rpm

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        key = d.pop("key")

        def _parse_last_used_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_used_at_type_0 = isoparse(data)

                return last_used_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        last_used_at = _parse_last_used_at(d.pop("last_used_at"))

        name = d.pop("name")

        prefix = d.pop("prefix")

        def _parse_revoked_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                revoked_at_type_0 = isoparse(data)

                return revoked_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        revoked_at = _parse_revoked_at(d.pop("revoked_at"))

        scopes = cast(list[str], d.pop("scopes"))

        def _parse_created_by(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        created_by = _parse_created_by(d.pop("created_by", UNSET))

        def _parse_daily_quota(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        daily_quota = _parse_daily_quota(d.pop("daily_quota", UNSET))

        def _parse_expires_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                expires_at_type_0 = isoparse(data)

                return expires_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        expires_at = _parse_expires_at(d.pop("expires_at", UNSET))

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

        key_created = cls(
            created_at=created_at,
            id=id,
            key=key,
            last_used_at=last_used_at,
            name=name,
            prefix=prefix,
            revoked_at=revoked_at,
            scopes=scopes,
            created_by=created_by,
            daily_quota=daily_quota,
            expires_at=expires_at,
            max_concurrency=max_concurrency,
            mcp_flow_tools=mcp_flow_tools,
            rate_limit_rpm=rate_limit_rpm,
        )

        key_created.additional_properties = d
        return key_created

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
