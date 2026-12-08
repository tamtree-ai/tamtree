from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.plugin_set_revision_out import PluginSetRevisionOut


T = TypeVar("T", bound="PluginSetOut")


@_attrs_define
class PluginSetOut:
    """
    Attributes:
        current (Union['PluginSetRevisionOut', None]):
        history (list['PluginSetRevisionOut']):
        set_hash (str):
    """

    current: Union["PluginSetRevisionOut", None]
    history: list["PluginSetRevisionOut"]
    set_hash: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.plugin_set_revision_out import PluginSetRevisionOut

        current: Union[None, dict[str, Any]]
        if isinstance(self.current, PluginSetRevisionOut):
            current = self.current.to_dict()
        else:
            current = self.current

        history = []
        for history_item_data in self.history:
            history_item = history_item_data.to_dict()
            history.append(history_item)

        set_hash = self.set_hash

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "current": current,
                "history": history,
                "set_hash": set_hash,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.plugin_set_revision_out import PluginSetRevisionOut

        d = dict(src_dict)

        def _parse_current(data: object) -> Union["PluginSetRevisionOut", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                current_type_0 = PluginSetRevisionOut.from_dict(data)

                return current_type_0
            except:  # noqa: E722
                pass
            return cast(Union["PluginSetRevisionOut", None], data)

        current = _parse_current(d.pop("current"))

        history = []
        _history = d.pop("history")
        for history_item_data in _history:
            history_item = PluginSetRevisionOut.from_dict(history_item_data)

            history.append(history_item)

        set_hash = d.pop("set_hash")

        plugin_set_out = cls(
            current=current,
            history=history,
            set_hash=set_hash,
        )

        plugin_set_out.additional_properties = d
        return plugin_set_out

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
