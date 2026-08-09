from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="UpdatePreviewOut")


@_attrs_define
class UpdatePreviewOut:
    """
    Attributes:
        current_md (str):
        unchanged (bool):
        upstream_md (str):
        upstream_commit (Union[None, Unset, str]):
    """

    current_md: str
    unchanged: bool
    upstream_md: str
    upstream_commit: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        current_md = self.current_md

        unchanged = self.unchanged

        upstream_md = self.upstream_md

        upstream_commit: Union[None, Unset, str]
        if isinstance(self.upstream_commit, Unset):
            upstream_commit = UNSET
        else:
            upstream_commit = self.upstream_commit

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "current_md": current_md,
                "unchanged": unchanged,
                "upstream_md": upstream_md,
            }
        )
        if upstream_commit is not UNSET:
            field_dict["upstream_commit"] = upstream_commit

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        current_md = d.pop("current_md")

        unchanged = d.pop("unchanged")

        upstream_md = d.pop("upstream_md")

        def _parse_upstream_commit(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        upstream_commit = _parse_upstream_commit(d.pop("upstream_commit", UNSET))

        update_preview_out = cls(
            current_md=current_md,
            unchanged=unchanged,
            upstream_md=upstream_md,
            upstream_commit=upstream_commit,
        )

        update_preview_out.additional_properties = d
        return update_preview_out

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
