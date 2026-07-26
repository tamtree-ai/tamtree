import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="ComponentStateOut")


@_attrs_define
class ComponentStateOut:
    """
    Attributes:
        booted_at (Union[None, datetime.datetime]):
        component (str):
        converged (bool):
        requirements (list[str]):
        set_hash (Union[None, str]):
    """

    booted_at: Union[None, datetime.datetime]
    component: str
    converged: bool
    requirements: list[str]
    set_hash: Union[None, str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        booted_at: Union[None, str]
        if isinstance(self.booted_at, datetime.datetime):
            booted_at = self.booted_at.isoformat()
        else:
            booted_at = self.booted_at

        component = self.component

        converged = self.converged

        requirements = self.requirements

        set_hash: Union[None, str]
        set_hash = self.set_hash

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "booted_at": booted_at,
                "component": component,
                "converged": converged,
                "requirements": requirements,
                "set_hash": set_hash,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_booted_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                booted_at_type_0 = isoparse(data)

                return booted_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        booted_at = _parse_booted_at(d.pop("booted_at"))

        component = d.pop("component")

        converged = d.pop("converged")

        requirements = cast(list[str], d.pop("requirements"))

        def _parse_set_hash(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        set_hash = _parse_set_hash(d.pop("set_hash"))

        component_state_out = cls(
            booted_at=booted_at,
            component=component,
            converged=converged,
            requirements=requirements,
            set_hash=set_hash,
        )

        component_state_out.additional_properties = d
        return component_state_out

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
