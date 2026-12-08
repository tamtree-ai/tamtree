from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ShapeNodeOut")


@_attrs_define
class ShapeNodeOut:
    """
    Attributes:
        g (Union[None, str]):
        i (int):
        k (str):
    """

    g: Union[None, str]
    i: int
    k: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        g: Union[None, str]
        g = self.g

        i = self.i

        k = self.k

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "g": g,
                "i": i,
                "k": k,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_g(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        g = _parse_g(d.pop("g"))

        i = d.pop("i")

        k = d.pop("k")

        shape_node_out = cls(
            g=g,
            i=i,
            k=k,
        )

        shape_node_out.additional_properties = d
        return shape_node_out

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
