from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="Connection")


@_attrs_define
class Connection:
    """
    Attributes:
        from_node (str):
        to_node (str):
        from_port (Union[Unset, str]):  Default: 'main'.
        to_port (Union[Unset, str]):  Default: 'main'.
    """

    from_node: str
    to_node: str
    from_port: Union[Unset, str] = "main"
    to_port: Union[Unset, str] = "main"

    def to_dict(self) -> dict[str, Any]:
        from_node = self.from_node

        to_node = self.to_node

        from_port = self.from_port

        to_port = self.to_port

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "from_node": from_node,
                "to_node": to_node,
            }
        )
        if from_port is not UNSET:
            field_dict["from_port"] = from_port
        if to_port is not UNSET:
            field_dict["to_port"] = to_port

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        from_node = d.pop("from_node")

        to_node = d.pop("to_node")

        from_port = d.pop("from_port", UNSET)

        to_port = d.pop("to_port", UNSET)

        connection = cls(
            from_node=from_node,
            to_node=to_node,
            from_port=from_port,
            to_port=to_port,
        )

        return connection
