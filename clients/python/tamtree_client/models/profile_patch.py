from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.profile_patch_preferences_type_0 import ProfilePatchPreferencesType0


T = TypeVar("T", bound="ProfilePatch")


@_attrs_define
class ProfilePatch:
    """Partial update: a field left out is untouched; an explicit null clears
    a nullable field. `preferences` is merged key by key.

        Attributes:
            avatar_preset (Union[None, Unset, str]):
            job_title (Union[None, Unset, str]):
            name (Union[None, Unset, str]):
            phone (Union[None, Unset, str]):
            preferences (Union['ProfilePatchPreferencesType0', None, Unset]):
            timezone (Union[None, Unset, str]):
    """

    avatar_preset: Union[None, Unset, str] = UNSET
    job_title: Union[None, Unset, str] = UNSET
    name: Union[None, Unset, str] = UNSET
    phone: Union[None, Unset, str] = UNSET
    preferences: Union["ProfilePatchPreferencesType0", None, Unset] = UNSET
    timezone: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.profile_patch_preferences_type_0 import ProfilePatchPreferencesType0

        avatar_preset: Union[None, Unset, str]
        if isinstance(self.avatar_preset, Unset):
            avatar_preset = UNSET
        else:
            avatar_preset = self.avatar_preset

        job_title: Union[None, Unset, str]
        if isinstance(self.job_title, Unset):
            job_title = UNSET
        else:
            job_title = self.job_title

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        phone: Union[None, Unset, str]
        if isinstance(self.phone, Unset):
            phone = UNSET
        else:
            phone = self.phone

        preferences: Union[None, Unset, dict[str, Any]]
        if isinstance(self.preferences, Unset):
            preferences = UNSET
        elif isinstance(self.preferences, ProfilePatchPreferencesType0):
            preferences = self.preferences.to_dict()
        else:
            preferences = self.preferences

        timezone: Union[None, Unset, str]
        if isinstance(self.timezone, Unset):
            timezone = UNSET
        else:
            timezone = self.timezone

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if avatar_preset is not UNSET:
            field_dict["avatar_preset"] = avatar_preset
        if job_title is not UNSET:
            field_dict["job_title"] = job_title
        if name is not UNSET:
            field_dict["name"] = name
        if phone is not UNSET:
            field_dict["phone"] = phone
        if preferences is not UNSET:
            field_dict["preferences"] = preferences
        if timezone is not UNSET:
            field_dict["timezone"] = timezone

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.profile_patch_preferences_type_0 import ProfilePatchPreferencesType0

        d = dict(src_dict)

        def _parse_avatar_preset(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        avatar_preset = _parse_avatar_preset(d.pop("avatar_preset", UNSET))

        def _parse_job_title(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        job_title = _parse_job_title(d.pop("job_title", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_phone(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        phone = _parse_phone(d.pop("phone", UNSET))

        def _parse_preferences(data: object) -> Union["ProfilePatchPreferencesType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                preferences_type_0 = ProfilePatchPreferencesType0.from_dict(data)

                return preferences_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ProfilePatchPreferencesType0", None, Unset], data)

        preferences = _parse_preferences(d.pop("preferences", UNSET))

        def _parse_timezone(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        timezone = _parse_timezone(d.pop("timezone", UNSET))

        profile_patch = cls(
            avatar_preset=avatar_preset,
            job_title=job_title,
            name=name,
            phone=phone,
            preferences=preferences,
            timezone=timezone,
        )

        return profile_patch
