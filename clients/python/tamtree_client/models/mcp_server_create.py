from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.mcp_server_create_auth_type import McpServerCreateAuthType
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.mcp_server_create_auth import McpServerCreateAuth


T = TypeVar("T", bound="McpServerCreate")


@_attrs_define
class McpServerCreate:
    """
    Attributes:
        name (str):
        url (str):
        auth (Union[Unset, McpServerCreateAuth]):
        auth_type (Union[Unset, McpServerCreateAuthType]):  Default: McpServerCreateAuthType.NONE.
    """

    name: str
    url: str
    auth: Union[Unset, "McpServerCreateAuth"] = UNSET
    auth_type: Union[Unset, McpServerCreateAuthType] = McpServerCreateAuthType.NONE
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        url = self.url

        auth: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.auth, Unset):
            auth = self.auth.to_dict()

        auth_type: Union[Unset, str] = UNSET
        if not isinstance(self.auth_type, Unset):
            auth_type = self.auth_type.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "url": url,
            }
        )
        if auth is not UNSET:
            field_dict["auth"] = auth
        if auth_type is not UNSET:
            field_dict["auth_type"] = auth_type

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.mcp_server_create_auth import McpServerCreateAuth

        d = dict(src_dict)
        name = d.pop("name")

        url = d.pop("url")

        _auth = d.pop("auth", UNSET)
        auth: Union[Unset, McpServerCreateAuth]
        if isinstance(_auth, Unset):
            auth = UNSET
        else:
            auth = McpServerCreateAuth.from_dict(_auth)

        _auth_type = d.pop("auth_type", UNSET)
        auth_type: Union[Unset, McpServerCreateAuthType]
        if isinstance(_auth_type, Unset):
            auth_type = UNSET
        else:
            auth_type = McpServerCreateAuthType(_auth_type)

        mcp_server_create = cls(
            name=name,
            url=url,
            auth=auth,
            auth_type=auth_type,
        )

        mcp_server_create.additional_properties = d
        return mcp_server_create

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
