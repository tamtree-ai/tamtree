from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.model_ref_out import ModelRefOut
    from ..models.plugin_state_out import PluginStateOut
    from ..models.settings_out_budget_type_0 import SettingsOutBudgetType0


T = TypeVar("T", bound="SettingsOut")


@_attrs_define
class SettingsOut:
    """The settings an agent may read: the budget, the default chat model and
    which plugins are on. Members, roles, policies, guardrails and export
    targets are not exposed here (or anywhere on `/v1`).

        Attributes:
            budget (Union['SettingsOutBudgetType0', None]):
            default_model (Union['ModelRefOut', None]):
            plugins (list['PluginStateOut']):
    """

    budget: Union["SettingsOutBudgetType0", None]
    default_model: Union["ModelRefOut", None]
    plugins: list["PluginStateOut"]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.model_ref_out import ModelRefOut
        from ..models.settings_out_budget_type_0 import SettingsOutBudgetType0

        budget: Union[None, dict[str, Any]]
        if isinstance(self.budget, SettingsOutBudgetType0):
            budget = self.budget.to_dict()
        else:
            budget = self.budget

        default_model: Union[None, dict[str, Any]]
        if isinstance(self.default_model, ModelRefOut):
            default_model = self.default_model.to_dict()
        else:
            default_model = self.default_model

        plugins = []
        for plugins_item_data in self.plugins:
            plugins_item = plugins_item_data.to_dict()
            plugins.append(plugins_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "budget": budget,
                "default_model": default_model,
                "plugins": plugins,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.model_ref_out import ModelRefOut
        from ..models.plugin_state_out import PluginStateOut
        from ..models.settings_out_budget_type_0 import SettingsOutBudgetType0

        d = dict(src_dict)

        def _parse_budget(data: object) -> Union["SettingsOutBudgetType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                budget_type_0 = SettingsOutBudgetType0.from_dict(data)

                return budget_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SettingsOutBudgetType0", None], data)

        budget = _parse_budget(d.pop("budget"))

        def _parse_default_model(data: object) -> Union["ModelRefOut", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                default_model_type_0 = ModelRefOut.from_dict(data)

                return default_model_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ModelRefOut", None], data)

        default_model = _parse_default_model(d.pop("default_model"))

        plugins = []
        _plugins = d.pop("plugins")
        for plugins_item_data in _plugins:
            plugins_item = PluginStateOut.from_dict(plugins_item_data)

            plugins.append(plugins_item)

        settings_out = cls(
            budget=budget,
            default_model=default_model,
            plugins=plugins,
        )

        settings_out.additional_properties = d
        return settings_out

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
