from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.item_binary_type_0 import ItemBinaryType0
    from ..models.item_json import ItemJson


T = TypeVar("T", bound="Item")


@_attrs_define
class Item:
    """One unit of data on a port; `json` carries structured data, `binary` named attachments.

    Attributes:
        binary (Union['ItemBinaryType0', None, Unset]):
        json (Union[Unset, ItemJson]):
    """

    binary: Union["ItemBinaryType0", None, Unset] = UNSET
    json: Union[Unset, "ItemJson"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.item_binary_type_0 import ItemBinaryType0

        binary: Union[None, Unset, dict[str, Any]]
        if isinstance(self.binary, Unset):
            binary = UNSET
        elif isinstance(self.binary, ItemBinaryType0):
            binary = self.binary.to_dict()
        else:
            binary = self.binary

        json: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.json, Unset):
            json = self.json.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if binary is not UNSET:
            field_dict["binary"] = binary
        if json is not UNSET:
            field_dict["json"] = json

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.item_binary_type_0 import ItemBinaryType0
        from ..models.item_json import ItemJson

        d = dict(src_dict)

        def _parse_binary(data: object) -> Union["ItemBinaryType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                binary_type_0 = ItemBinaryType0.from_dict(data)

                return binary_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ItemBinaryType0", None, Unset], data)

        binary = _parse_binary(d.pop("binary", UNSET))

        _json = d.pop("json", UNSET)
        json: Union[Unset, ItemJson]
        if isinstance(_json, Unset):
            json = UNSET
        else:
            json = ItemJson.from_dict(_json)

        item = cls(
            binary=binary,
            json=json,
        )

        item.additional_properties = d
        return item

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
