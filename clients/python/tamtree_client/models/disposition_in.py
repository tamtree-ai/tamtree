from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="DispositionIn")


@_attrs_define
class DispositionIn:
    """A12: what to do about one collision `inspect` reported (`07 §2.4`).

    Attributes:
        action (Union[Unset, str]):  Default: 'rename'.
        apply_delta (Union[Unset, bool]):  Default: False.
        name (Union[None, Unset, str]):
        target_id (Union[None, Unset, str]):
    """

    action: Union[Unset, str] = "rename"
    apply_delta: Union[Unset, bool] = False
    name: Union[None, Unset, str] = UNSET
    target_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        action = self.action

        apply_delta = self.apply_delta

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        target_id: Union[None, Unset, str]
        if isinstance(self.target_id, Unset):
            target_id = UNSET
        else:
            target_id = self.target_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if action is not UNSET:
            field_dict["action"] = action
        if apply_delta is not UNSET:
            field_dict["apply_delta"] = apply_delta
        if name is not UNSET:
            field_dict["name"] = name
        if target_id is not UNSET:
            field_dict["target_id"] = target_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        action = d.pop("action", UNSET)

        apply_delta = d.pop("apply_delta", UNSET)

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_target_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        target_id = _parse_target_id(d.pop("target_id", UNSET))

        disposition_in = cls(
            action=action,
            apply_delta=apply_delta,
            name=name,
            target_id=target_id,
        )

        disposition_in.additional_properties = d
        return disposition_in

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
