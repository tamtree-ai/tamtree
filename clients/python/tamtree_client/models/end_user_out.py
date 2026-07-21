import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.identity_out import IdentityOut


T = TypeVar("T", bound="EndUserOut")


@_attrs_define
class EndUserOut:
    """
    Attributes:
        conversation_count (int):
        created_at (datetime.datetime):
        display_name (str):
        id (str):
        identities (list['IdentityOut']):
        updated_at (datetime.datetime):
    """

    conversation_count: int
    created_at: datetime.datetime
    display_name: str
    id: str
    identities: list["IdentityOut"]
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        conversation_count = self.conversation_count

        created_at = self.created_at.isoformat()

        display_name = self.display_name

        id = self.id

        identities = []
        for identities_item_data in self.identities:
            identities_item = identities_item_data.to_dict()
            identities.append(identities_item)

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "conversation_count": conversation_count,
                "created_at": created_at,
                "display_name": display_name,
                "id": id,
                "identities": identities,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.identity_out import IdentityOut

        d = dict(src_dict)
        conversation_count = d.pop("conversation_count")

        created_at = isoparse(d.pop("created_at"))

        display_name = d.pop("display_name")

        id = d.pop("id")

        identities = []
        _identities = d.pop("identities")
        for identities_item_data in _identities:
            identities_item = IdentityOut.from_dict(identities_item_data)

            identities.append(identities_item)

        updated_at = isoparse(d.pop("updated_at"))

        end_user_out = cls(
            conversation_count=conversation_count,
            created_at=created_at,
            display_name=display_name,
            id=id,
            identities=identities,
            updated_at=updated_at,
        )

        end_user_out.additional_properties = d
        return end_user_out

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
