from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.avatar_out_kind import AvatarOutKind
from ..types import UNSET, Unset

T = TypeVar("T", bound="AvatarOut")


@_attrs_define
class AvatarOut:
    """
    Attributes:
        kind (Union[Unset, AvatarOutKind]):  Default: AvatarOutKind.INITIALS.
        preset (Union[None, Unset, str]):
        url (Union[None, Unset, str]):
    """

    kind: Union[Unset, AvatarOutKind] = AvatarOutKind.INITIALS
    preset: Union[None, Unset, str] = UNSET
    url: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind: Union[Unset, str] = UNSET
        if not isinstance(self.kind, Unset):
            kind = self.kind.value

        preset: Union[None, Unset, str]
        if isinstance(self.preset, Unset):
            preset = UNSET
        else:
            preset = self.preset

        url: Union[None, Unset, str]
        if isinstance(self.url, Unset):
            url = UNSET
        else:
            url = self.url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if kind is not UNSET:
            field_dict["kind"] = kind
        if preset is not UNSET:
            field_dict["preset"] = preset
        if url is not UNSET:
            field_dict["url"] = url

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        _kind = d.pop("kind", UNSET)
        kind: Union[Unset, AvatarOutKind]
        if isinstance(_kind, Unset):
            kind = UNSET
        else:
            kind = AvatarOutKind(_kind)

        def _parse_preset(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        preset = _parse_preset(d.pop("preset", UNSET))

        def _parse_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        url = _parse_url(d.pop("url", UNSET))

        avatar_out = cls(
            kind=kind,
            preset=preset,
            url=url,
        )

        avatar_out.additional_properties = d
        return avatar_out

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
