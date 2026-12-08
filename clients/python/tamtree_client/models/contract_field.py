from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="ContractField")


@_attrs_define
class ContractField:
    """One insertable field of a resolved contract.

    `expression` is the subscript path to append to a `$json` / `$node(...).json`
    reference — expressions have no dot access, so it is `["customer"]["name"]`, never
    `.customer.name`. `path` is the same thing for a human to read.

        Attributes:
            expression (str):
            name (str):
            path (str):
            type_ (str):
            children (Union[Unset, list['ContractField']]):
            description (Union[None, Unset, str]):
            required (Union[Unset, bool]):  Default: False.
            sample (Union[None, Unset, str]):
    """

    expression: str
    name: str
    path: str
    type_: str
    children: Union[Unset, list["ContractField"]] = UNSET
    description: Union[None, Unset, str] = UNSET
    required: Union[Unset, bool] = False
    sample: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        expression = self.expression

        name = self.name

        path = self.path

        type_ = self.type_

        children: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.children, Unset):
            children = []
            for children_item_data in self.children:
                children_item = children_item_data.to_dict()
                children.append(children_item)

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        required = self.required

        sample: Union[None, Unset, str]
        if isinstance(self.sample, Unset):
            sample = UNSET
        else:
            sample = self.sample

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "expression": expression,
                "name": name,
                "path": path,
                "type": type_,
            }
        )
        if children is not UNSET:
            field_dict["children"] = children
        if description is not UNSET:
            field_dict["description"] = description
        if required is not UNSET:
            field_dict["required"] = required
        if sample is not UNSET:
            field_dict["sample"] = sample

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        expression = d.pop("expression")

        name = d.pop("name")

        path = d.pop("path")

        type_ = d.pop("type")

        children = []
        _children = d.pop("children", UNSET)
        for children_item_data in _children or []:
            children_item = ContractField.from_dict(children_item_data)

            children.append(children_item)

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        required = d.pop("required", UNSET)

        def _parse_sample(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        sample = _parse_sample(d.pop("sample", UNSET))

        contract_field = cls(
            expression=expression,
            name=name,
            path=path,
            type_=type_,
            children=children,
            description=description,
            required=required,
            sample=sample,
        )

        return contract_field
