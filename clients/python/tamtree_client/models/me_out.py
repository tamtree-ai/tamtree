from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.me_capabilities import MeCapabilities


T = TypeVar("T", bound="MeOut")


@_attrs_define
class MeOut:
    """
    Attributes:
        email (str):
        id (str):
        name (str):
        role (str):
        workspace_id (str):
        workspace_name (str):
        capabilities (Union['MeCapabilities', None, Unset]):
        permissions (Union[Unset, list[str]]):
        resource_scoped (Union[Unset, bool]):  Default: False.
    """

    email: str
    id: str
    name: str
    role: str
    workspace_id: str
    workspace_name: str
    capabilities: Union["MeCapabilities", None, Unset] = UNSET
    permissions: Union[Unset, list[str]] = UNSET
    resource_scoped: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.me_capabilities import MeCapabilities

        email = self.email

        id = self.id

        name = self.name

        role = self.role

        workspace_id = self.workspace_id

        workspace_name = self.workspace_name

        capabilities: Union[None, Unset, dict[str, Any]]
        if isinstance(self.capabilities, Unset):
            capabilities = UNSET
        elif isinstance(self.capabilities, MeCapabilities):
            capabilities = self.capabilities.to_dict()
        else:
            capabilities = self.capabilities

        permissions: Union[Unset, list[str]] = UNSET
        if not isinstance(self.permissions, Unset):
            permissions = self.permissions

        resource_scoped = self.resource_scoped

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "email": email,
                "id": id,
                "name": name,
                "role": role,
                "workspace_id": workspace_id,
                "workspace_name": workspace_name,
            }
        )
        if capabilities is not UNSET:
            field_dict["capabilities"] = capabilities
        if permissions is not UNSET:
            field_dict["permissions"] = permissions
        if resource_scoped is not UNSET:
            field_dict["resource_scoped"] = resource_scoped

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.me_capabilities import MeCapabilities

        d = dict(src_dict)
        email = d.pop("email")

        id = d.pop("id")

        name = d.pop("name")

        role = d.pop("role")

        workspace_id = d.pop("workspace_id")

        workspace_name = d.pop("workspace_name")

        def _parse_capabilities(data: object) -> Union["MeCapabilities", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                capabilities_type_0 = MeCapabilities.from_dict(data)

                return capabilities_type_0
            except:  # noqa: E722
                pass
            return cast(Union["MeCapabilities", None, Unset], data)

        capabilities = _parse_capabilities(d.pop("capabilities", UNSET))

        permissions = cast(list[str], d.pop("permissions", UNSET))

        resource_scoped = d.pop("resource_scoped", UNSET)

        me_out = cls(
            email=email,
            id=id,
            name=name,
            role=role,
            workspace_id=workspace_id,
            workspace_name=workspace_name,
            capabilities=capabilities,
            permissions=permissions,
            resource_scoped=resource_scoped,
        )

        me_out.additional_properties = d
        return me_out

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
