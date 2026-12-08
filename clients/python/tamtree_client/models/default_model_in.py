from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="DefaultModelIn")


@_attrs_define
class DefaultModelIn:
    """
    Attributes:
        profile_id (str):
    """

    profile_id: str

    def to_dict(self) -> dict[str, Any]:
        profile_id = self.profile_id

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "profile_id": profile_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        profile_id = d.pop("profile_id")

        default_model_in = cls(
            profile_id=profile_id,
        )

        return default_model_in
