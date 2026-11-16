import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.member_out_role import MemberOutRole
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.avatar_out import AvatarOut


T = TypeVar("T", bound="MemberOut")


@_attrs_define
class MemberOut:
    """
    Attributes:
        created_at (datetime.datetime):
        email (str):
        name (str):
        role (MemberOutRole):
        user_id (str):
        avatar (Union[Unset, AvatarOut]):
        job_title (Union[None, Unset, str]):
    """

    created_at: datetime.datetime
    email: str
    name: str
    role: MemberOutRole
    user_id: str
    avatar: Union[Unset, "AvatarOut"] = UNSET
    job_title: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        email = self.email

        name = self.name

        role = self.role.value

        user_id = self.user_id

        avatar: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.avatar, Unset):
            avatar = self.avatar.to_dict()

        job_title: Union[None, Unset, str]
        if isinstance(self.job_title, Unset):
            job_title = UNSET
        else:
            job_title = self.job_title

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "email": email,
                "name": name,
                "role": role,
                "user_id": user_id,
            }
        )
        if avatar is not UNSET:
            field_dict["avatar"] = avatar
        if job_title is not UNSET:
            field_dict["job_title"] = job_title

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.avatar_out import AvatarOut

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        email = d.pop("email")

        name = d.pop("name")

        role = MemberOutRole(d.pop("role"))

        user_id = d.pop("user_id")

        _avatar = d.pop("avatar", UNSET)
        avatar: Union[Unset, AvatarOut]
        if isinstance(_avatar, Unset):
            avatar = UNSET
        else:
            avatar = AvatarOut.from_dict(_avatar)

        def _parse_job_title(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        job_title = _parse_job_title(d.pop("job_title", UNSET))

        member_out = cls(
            created_at=created_at,
            email=email,
            name=name,
            role=role,
            user_id=user_id,
            avatar=avatar,
            job_title=job_title,
        )

        member_out.additional_properties = d
        return member_out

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
