from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="EmailChangeBody")


@_attrs_define
class EmailChangeBody:
    """
    Attributes:
        current_password (str):
        new_email (str):
    """

    current_password: str
    new_email: str

    def to_dict(self) -> dict[str, Any]:
        current_password = self.current_password

        new_email = self.new_email

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "current_password": current_password,
                "new_email": new_email,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        current_password = d.pop("current_password")

        new_email = d.pop("new_email")

        email_change_body = cls(
            current_password=current_password,
            new_email=new_email,
        )

        return email_change_body
