from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.component_state_out import ComponentStateOut
    from ..models.plugin_set_revision_out import PluginSetRevisionOut


T = TypeVar("T", bound="RolloutOut")


@_attrs_define
class RolloutOut:
    """
    Attributes:
        components (list['ComponentStateOut']):
        converged (bool):
        desired (Union['PluginSetRevisionOut', None]):
        desired_set_hash (str):
    """

    components: list["ComponentStateOut"]
    converged: bool
    desired: Union["PluginSetRevisionOut", None]
    desired_set_hash: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.plugin_set_revision_out import PluginSetRevisionOut

        components = []
        for components_item_data in self.components:
            components_item = components_item_data.to_dict()
            components.append(components_item)

        converged = self.converged

        desired: Union[None, dict[str, Any]]
        if isinstance(self.desired, PluginSetRevisionOut):
            desired = self.desired.to_dict()
        else:
            desired = self.desired

        desired_set_hash = self.desired_set_hash

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "components": components,
                "converged": converged,
                "desired": desired,
                "desired_set_hash": desired_set_hash,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.component_state_out import ComponentStateOut
        from ..models.plugin_set_revision_out import PluginSetRevisionOut

        d = dict(src_dict)
        components = []
        _components = d.pop("components")
        for components_item_data in _components:
            components_item = ComponentStateOut.from_dict(components_item_data)

            components.append(components_item)

        converged = d.pop("converged")

        def _parse_desired(data: object) -> Union["PluginSetRevisionOut", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                desired_type_0 = PluginSetRevisionOut.from_dict(data)

                return desired_type_0
            except:  # noqa: E722
                pass
            return cast(Union["PluginSetRevisionOut", None], data)

        desired = _parse_desired(d.pop("desired"))

        desired_set_hash = d.pop("desired_set_hash")

        rollout_out = cls(
            components=components,
            converged=converged,
            desired=desired,
            desired_set_hash=desired_set_hash,
        )

        rollout_out.additional_properties = d
        return rollout_out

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
