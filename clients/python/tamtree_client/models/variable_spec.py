from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.variable_spec_type import VariableSpecType
from ..types import UNSET, Unset

T = TypeVar("T", bound="VariableSpec")


@_attrs_define
class VariableSpec:
    """One run-scoped variable a flow declares (§6.7 `$vars`).

    Declared here rather than sprung into being by whoever writes first, so a
    typo fails in the editor instead of resolving to `None` at 3am, and so the
    editor can offer the names before any of them has ever been written.

    The type vocabulary is `ParamType`'s, deliberately — a flow author already
    knows those four words from every node's config, and `json` is the escape
    hatch for a list or an object.

        Attributes:
            name (str):
            type_ (VariableSpecType):
            default (Union[Unset, Any]):
            description (Union[None, Unset, str]):
    """

    name: str
    type_: VariableSpecType
    default: Union[Unset, Any] = UNSET
    description: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        type_ = self.type_.value

        default = self.default

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "type": type_,
            }
        )
        if default is not UNSET:
            field_dict["default"] = default
        if description is not UNSET:
            field_dict["description"] = description

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        type_ = VariableSpecType(d.pop("type"))

        default = d.pop("default", UNSET)

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        variable_spec = cls(
            name=name,
            type_=type_,
            default=default,
            description=description,
        )

        return variable_spec
