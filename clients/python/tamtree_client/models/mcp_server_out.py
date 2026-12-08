import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.mcp_server_out_auth_status import McpServerOutAuthStatus
from ..types import UNSET, Unset

T = TypeVar("T", bound="McpServerOut")


@_attrs_define
class McpServerOut:
    """
    Attributes:
        created_at (datetime.datetime):
        id (str):
        last_error (Union[None, str]):
        last_sync_at (Union[None, datetime.datetime]):
        name (str):
        status (str):
        updated_at (datetime.datetime):
        url (str):
        auth_status (Union[Unset, McpServerOutAuthStatus]):  Default: McpServerOutAuthStatus.PUBLIC.
        auth_type (Union[Unset, str]):  Default: 'none'.
        authorize_url (Union[None, Unset, str]):
        credential_id (Union[None, Unset, str]):
        description (Union[Unset, str]):  Default: ''.
        tool_count (Union[Unset, int]):  Default: 0.
    """

    created_at: datetime.datetime
    id: str
    last_error: Union[None, str]
    last_sync_at: Union[None, datetime.datetime]
    name: str
    status: str
    updated_at: datetime.datetime
    url: str
    auth_status: Union[Unset, McpServerOutAuthStatus] = McpServerOutAuthStatus.PUBLIC
    auth_type: Union[Unset, str] = "none"
    authorize_url: Union[None, Unset, str] = UNSET
    credential_id: Union[None, Unset, str] = UNSET
    description: Union[Unset, str] = ""
    tool_count: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        id = self.id

        last_error: Union[None, str]
        last_error = self.last_error

        last_sync_at: Union[None, str]
        if isinstance(self.last_sync_at, datetime.datetime):
            last_sync_at = self.last_sync_at.isoformat()
        else:
            last_sync_at = self.last_sync_at

        name = self.name

        status = self.status

        updated_at = self.updated_at.isoformat()

        url = self.url

        auth_status: Union[Unset, str] = UNSET
        if not isinstance(self.auth_status, Unset):
            auth_status = self.auth_status.value

        auth_type = self.auth_type

        authorize_url: Union[None, Unset, str]
        if isinstance(self.authorize_url, Unset):
            authorize_url = UNSET
        else:
            authorize_url = self.authorize_url

        credential_id: Union[None, Unset, str]
        if isinstance(self.credential_id, Unset):
            credential_id = UNSET
        else:
            credential_id = self.credential_id

        description = self.description

        tool_count = self.tool_count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "id": id,
                "last_error": last_error,
                "last_sync_at": last_sync_at,
                "name": name,
                "status": status,
                "updated_at": updated_at,
                "url": url,
            }
        )
        if auth_status is not UNSET:
            field_dict["auth_status"] = auth_status
        if auth_type is not UNSET:
            field_dict["auth_type"] = auth_type
        if authorize_url is not UNSET:
            field_dict["authorize_url"] = authorize_url
        if credential_id is not UNSET:
            field_dict["credential_id"] = credential_id
        if description is not UNSET:
            field_dict["description"] = description
        if tool_count is not UNSET:
            field_dict["tool_count"] = tool_count

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        def _parse_last_error(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        last_error = _parse_last_error(d.pop("last_error"))

        def _parse_last_sync_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_sync_at_type_0 = isoparse(data)

                return last_sync_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        last_sync_at = _parse_last_sync_at(d.pop("last_sync_at"))

        name = d.pop("name")

        status = d.pop("status")

        updated_at = isoparse(d.pop("updated_at"))

        url = d.pop("url")

        _auth_status = d.pop("auth_status", UNSET)
        auth_status: Union[Unset, McpServerOutAuthStatus]
        if isinstance(_auth_status, Unset):
            auth_status = UNSET
        else:
            auth_status = McpServerOutAuthStatus(_auth_status)

        auth_type = d.pop("auth_type", UNSET)

        def _parse_authorize_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        authorize_url = _parse_authorize_url(d.pop("authorize_url", UNSET))

        def _parse_credential_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        credential_id = _parse_credential_id(d.pop("credential_id", UNSET))

        description = d.pop("description", UNSET)

        tool_count = d.pop("tool_count", UNSET)

        mcp_server_out = cls(
            created_at=created_at,
            id=id,
            last_error=last_error,
            last_sync_at=last_sync_at,
            name=name,
            status=status,
            updated_at=updated_at,
            url=url,
            auth_status=auth_status,
            auth_type=auth_type,
            authorize_url=authorize_url,
            credential_id=credential_id,
            description=description,
            tool_count=tool_count,
        )

        mcp_server_out.additional_properties = d
        return mcp_server_out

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
