from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="SkillWriteIn")


@_attrs_define
class SkillWriteIn:
    """
    Attributes:
        content_md (str):
    """

    content_md: str

    def to_dict(self) -> dict[str, Any]:
        content_md = self.content_md

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "content_md": content_md,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        content_md = d.pop("content_md")

        skill_write_in = cls(
            content_md=content_md,
        )

        return skill_write_in
