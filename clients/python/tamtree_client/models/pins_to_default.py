from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.pins_to_default_pins import PinsToDefaultPins
    from ..models.pins_to_default_ports import PinsToDefaultPorts


T = TypeVar("T", bound="PinsToDefault")


@_attrs_define
class PinsToDefault:
    """6.2 (D12): a flow's draft pins, to become its Default case.

    Attributes:
        pins (PinsToDefaultPins):
        ports (Union[Unset, PinsToDefaultPorts]):
        triggers (Union[Unset, list[str]]):
    """

    pins: "PinsToDefaultPins"
    ports: Union[Unset, "PinsToDefaultPorts"] = UNSET
    triggers: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        pins = self.pins.to_dict()

        ports: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.ports, Unset):
            ports = self.ports.to_dict()

        triggers: Union[Unset, list[str]] = UNSET
        if not isinstance(self.triggers, Unset):
            triggers = self.triggers

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "pins": pins,
            }
        )
        if ports is not UNSET:
            field_dict["ports"] = ports
        if triggers is not UNSET:
            field_dict["triggers"] = triggers

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.pins_to_default_pins import PinsToDefaultPins
        from ..models.pins_to_default_ports import PinsToDefaultPorts

        d = dict(src_dict)
        pins = PinsToDefaultPins.from_dict(d.pop("pins"))

        _ports = d.pop("ports", UNSET)
        ports: Union[Unset, PinsToDefaultPorts]
        if isinstance(_ports, Unset):
            ports = UNSET
        else:
            ports = PinsToDefaultPorts.from_dict(_ports)

        triggers = cast(list[str], d.pop("triggers", UNSET))

        pins_to_default = cls(
            pins=pins,
            ports=ports,
            triggers=triggers,
        )

        pins_to_default.additional_properties = d
        return pins_to_default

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
