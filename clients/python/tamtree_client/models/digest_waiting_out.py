from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.digest_key_out import DigestKeyOut


T = TypeVar("T", bound="DigestWaitingOut")


@_attrs_define
class DigestWaitingOut:
    """A Digest Trigger's panel (A11): what is waiting and when it goes.

    Attributes:
        digest_name (str):
        trigger_id (str):
        waiting_items (int):
        keys (Union[Unset, list['DigestKeyOut']]):
    """

    digest_name: str
    trigger_id: str
    waiting_items: int
    keys: Union[Unset, list["DigestKeyOut"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        digest_name = self.digest_name

        trigger_id = self.trigger_id

        waiting_items = self.waiting_items

        keys: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.keys, Unset):
            keys = []
            for keys_item_data in self.keys:
                keys_item = keys_item_data.to_dict()
                keys.append(keys_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "digest_name": digest_name,
                "trigger_id": trigger_id,
                "waiting_items": waiting_items,
            }
        )
        if keys is not UNSET:
            field_dict["keys"] = keys

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.digest_key_out import DigestKeyOut

        d = dict(src_dict)
        digest_name = d.pop("digest_name")

        trigger_id = d.pop("trigger_id")

        waiting_items = d.pop("waiting_items")

        keys = []
        _keys = d.pop("keys", UNSET)
        for keys_item_data in _keys or []:
            keys_item = DigestKeyOut.from_dict(keys_item_data)

            keys.append(keys_item)

        digest_waiting_out = cls(
            digest_name=digest_name,
            trigger_id=trigger_id,
            waiting_items=waiting_items,
            keys=keys,
        )

        digest_waiting_out.additional_properties = d
        return digest_waiting_out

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
