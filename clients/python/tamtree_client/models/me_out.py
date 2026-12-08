from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.avatar_out import AvatarOut
    from ..models.me_capabilities import MeCapabilities
    from ..models.preferences import Preferences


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
        avatar (Union[Unset, AvatarOut]):
        capabilities (Union['MeCapabilities', None, Unset]):
        job_title (Union[None, Unset, str]):
        permissions (Union[Unset, list[str]]):
        phone (Union[None, Unset, str]):
        preferences (Union[Unset, Preferences]): Per-account look-and-feel choices. `extra="forbid"` so a typo'd key is
            a 422, not a silently stored no-op.
        resource_scoped (Union[Unset, bool]):  Default: False.
        timezone (Union[None, Unset, str]):
    """

    email: str
    id: str
    name: str
    role: str
    workspace_id: str
    workspace_name: str
    avatar: Union[Unset, "AvatarOut"] = UNSET
    capabilities: Union["MeCapabilities", None, Unset] = UNSET
    job_title: Union[None, Unset, str] = UNSET
    permissions: Union[Unset, list[str]] = UNSET
    phone: Union[None, Unset, str] = UNSET
    preferences: Union[Unset, "Preferences"] = UNSET
    resource_scoped: Union[Unset, bool] = False
    timezone: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.me_capabilities import MeCapabilities

        email = self.email

        id = self.id

        name = self.name

        role = self.role

        workspace_id = self.workspace_id

        workspace_name = self.workspace_name

        avatar: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.avatar, Unset):
            avatar = self.avatar.to_dict()

        capabilities: Union[None, Unset, dict[str, Any]]
        if isinstance(self.capabilities, Unset):
            capabilities = UNSET
        elif isinstance(self.capabilities, MeCapabilities):
            capabilities = self.capabilities.to_dict()
        else:
            capabilities = self.capabilities

        job_title: Union[None, Unset, str]
        if isinstance(self.job_title, Unset):
            job_title = UNSET
        else:
            job_title = self.job_title

        permissions: Union[Unset, list[str]] = UNSET
        if not isinstance(self.permissions, Unset):
            permissions = self.permissions

        phone: Union[None, Unset, str]
        if isinstance(self.phone, Unset):
            phone = UNSET
        else:
            phone = self.phone

        preferences: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.preferences, Unset):
            preferences = self.preferences.to_dict()

        resource_scoped = self.resource_scoped

        timezone: Union[None, Unset, str]
        if isinstance(self.timezone, Unset):
            timezone = UNSET
        else:
            timezone = self.timezone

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
        if avatar is not UNSET:
            field_dict["avatar"] = avatar
        if capabilities is not UNSET:
            field_dict["capabilities"] = capabilities
        if job_title is not UNSET:
            field_dict["job_title"] = job_title
        if permissions is not UNSET:
            field_dict["permissions"] = permissions
        if phone is not UNSET:
            field_dict["phone"] = phone
        if preferences is not UNSET:
            field_dict["preferences"] = preferences
        if resource_scoped is not UNSET:
            field_dict["resource_scoped"] = resource_scoped
        if timezone is not UNSET:
            field_dict["timezone"] = timezone

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.avatar_out import AvatarOut
        from ..models.me_capabilities import MeCapabilities
        from ..models.preferences import Preferences

        d = dict(src_dict)
        email = d.pop("email")

        id = d.pop("id")

        name = d.pop("name")

        role = d.pop("role")

        workspace_id = d.pop("workspace_id")

        workspace_name = d.pop("workspace_name")

        _avatar = d.pop("avatar", UNSET)
        avatar: Union[Unset, AvatarOut]
        if isinstance(_avatar, Unset):
            avatar = UNSET
        else:
            avatar = AvatarOut.from_dict(_avatar)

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

        def _parse_job_title(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        job_title = _parse_job_title(d.pop("job_title", UNSET))

        permissions = cast(list[str], d.pop("permissions", UNSET))

        def _parse_phone(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        phone = _parse_phone(d.pop("phone", UNSET))

        _preferences = d.pop("preferences", UNSET)
        preferences: Union[Unset, Preferences]
        if isinstance(_preferences, Unset):
            preferences = UNSET
        else:
            preferences = Preferences.from_dict(_preferences)

        resource_scoped = d.pop("resource_scoped", UNSET)

        def _parse_timezone(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        timezone = _parse_timezone(d.pop("timezone", UNSET))

        me_out = cls(
            email=email,
            id=id,
            name=name,
            role=role,
            workspace_id=workspace_id,
            workspace_name=workspace_name,
            avatar=avatar,
            capabilities=capabilities,
            job_title=job_title,
            permissions=permissions,
            phone=phone,
            preferences=preferences,
            resource_scoped=resource_scoped,
            timezone=timezone,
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
