from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.widget_create_config import WidgetCreateConfig


T = TypeVar("T", bound="WidgetCreate")


@_attrs_define
class WidgetCreate:
    """
    Attributes:
        flow_id (str):
        name (str):
        allowed_origins (Union[Unset, list[str]]):
        config (Union[Unset, WidgetCreateConfig]):
        is_active (Union[Unset, bool]):  Default: True.
        rate_limit_rpm (Union[None, Unset, int]):
        widget_type (Union[Unset, str]):  Default: 'chat'.
    """

    flow_id: str
    name: str
    allowed_origins: Union[Unset, list[str]] = UNSET
    config: Union[Unset, "WidgetCreateConfig"] = UNSET
    is_active: Union[Unset, bool] = True
    rate_limit_rpm: Union[None, Unset, int] = UNSET
    widget_type: Union[Unset, str] = "chat"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        flow_id = self.flow_id

        name = self.name

        allowed_origins: Union[Unset, list[str]] = UNSET
        if not isinstance(self.allowed_origins, Unset):
            allowed_origins = self.allowed_origins

        config: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        is_active = self.is_active

        rate_limit_rpm: Union[None, Unset, int]
        if isinstance(self.rate_limit_rpm, Unset):
            rate_limit_rpm = UNSET
        else:
            rate_limit_rpm = self.rate_limit_rpm

        widget_type = self.widget_type

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "flow_id": flow_id,
                "name": name,
            }
        )
        if allowed_origins is not UNSET:
            field_dict["allowed_origins"] = allowed_origins
        if config is not UNSET:
            field_dict["config"] = config
        if is_active is not UNSET:
            field_dict["is_active"] = is_active
        if rate_limit_rpm is not UNSET:
            field_dict["rate_limit_rpm"] = rate_limit_rpm
        if widget_type is not UNSET:
            field_dict["widget_type"] = widget_type

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.widget_create_config import WidgetCreateConfig

        d = dict(src_dict)
        flow_id = d.pop("flow_id")

        name = d.pop("name")

        allowed_origins = cast(list[str], d.pop("allowed_origins", UNSET))

        _config = d.pop("config", UNSET)
        config: Union[Unset, WidgetCreateConfig]
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = WidgetCreateConfig.from_dict(_config)

        is_active = d.pop("is_active", UNSET)

        def _parse_rate_limit_rpm(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        rate_limit_rpm = _parse_rate_limit_rpm(d.pop("rate_limit_rpm", UNSET))

        widget_type = d.pop("widget_type", UNSET)

        widget_create = cls(
            flow_id=flow_id,
            name=name,
            allowed_origins=allowed_origins,
            config=config,
            is_active=is_active,
            rate_limit_rpm=rate_limit_rpm,
            widget_type=widget_type,
        )

        widget_create.additional_properties = d
        return widget_create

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
