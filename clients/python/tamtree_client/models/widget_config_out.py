from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.widget_config_out_config import WidgetConfigOutConfig


T = TypeVar("T", bound="WidgetConfigOut")


@_attrs_define
class WidgetConfigOut:
    """The public, secret-free display config the embed renders from.

    Attributes:
        config (WidgetConfigOutConfig):
        name (str):
        type_ (str):
        widget_id (str):
    """

    config: "WidgetConfigOutConfig"
    name: str
    type_: str
    widget_id: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        config = self.config.to_dict()

        name = self.name

        type_ = self.type_

        widget_id = self.widget_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "config": config,
                "name": name,
                "type": type_,
                "widget_id": widget_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.widget_config_out_config import WidgetConfigOutConfig

        d = dict(src_dict)
        config = WidgetConfigOutConfig.from_dict(d.pop("config"))

        name = d.pop("name")

        type_ = d.pop("type")

        widget_id = d.pop("widget_id")

        widget_config_out = cls(
            config=config,
            name=name,
            type_=type_,
            widget_id=widget_id,
        )

        widget_config_out.additional_properties = d
        return widget_config_out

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
