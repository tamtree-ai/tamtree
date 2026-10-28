from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.extension_out_health_type_0 import ExtensionOutHealthType0
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.extension_manifest import ExtensionManifest
    from ..models.extension_out_capabilities_type_0 import ExtensionOutCapabilitiesType0


T = TypeVar("T", bound="ExtensionOut")


@_attrs_define
class ExtensionOut:
    """
    Attributes:
        declared (bool): False when the implementation declares no ExtensionManifest and the one above was synthesized
            from its registered name. An author reading the inventory can tell 'not yet declared' from 'declared minimally'.
        family (str):
        manifest (ExtensionManifest): What an extension tells the platform about itself (§17.8).
        name (str):
        tier (str):
        capabilities (Union['ExtensionOutCapabilitiesType0', None, Unset]): Family-specific facts the UI needs beyond
            the manifest — AdapterCapabilities for vector stores, `dim` for embedding providers. Absent where a family has
            none.
        enabled (Union[Unset, bool]):  Default: True.
        health (Union[ExtensionOutHealthType0, None, Unset]):
        plugin (Union[None, Unset, str]):
    """

    declared: bool
    family: str
    manifest: "ExtensionManifest"
    name: str
    tier: str
    capabilities: Union["ExtensionOutCapabilitiesType0", None, Unset] = UNSET
    enabled: Union[Unset, bool] = True
    health: Union[ExtensionOutHealthType0, None, Unset] = UNSET
    plugin: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.extension_out_capabilities_type_0 import ExtensionOutCapabilitiesType0

        declared = self.declared

        family = self.family

        manifest = self.manifest.to_dict()

        name = self.name

        tier = self.tier

        capabilities: Union[None, Unset, dict[str, Any]]
        if isinstance(self.capabilities, Unset):
            capabilities = UNSET
        elif isinstance(self.capabilities, ExtensionOutCapabilitiesType0):
            capabilities = self.capabilities.to_dict()
        else:
            capabilities = self.capabilities

        enabled = self.enabled

        health: Union[None, Unset, str]
        if isinstance(self.health, Unset):
            health = UNSET
        elif isinstance(self.health, ExtensionOutHealthType0):
            health = self.health.value
        else:
            health = self.health

        plugin: Union[None, Unset, str]
        if isinstance(self.plugin, Unset):
            plugin = UNSET
        else:
            plugin = self.plugin

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "declared": declared,
                "family": family,
                "manifest": manifest,
                "name": name,
                "tier": tier,
            }
        )
        if capabilities is not UNSET:
            field_dict["capabilities"] = capabilities
        if enabled is not UNSET:
            field_dict["enabled"] = enabled
        if health is not UNSET:
            field_dict["health"] = health
        if plugin is not UNSET:
            field_dict["plugin"] = plugin

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.extension_manifest import ExtensionManifest
        from ..models.extension_out_capabilities_type_0 import ExtensionOutCapabilitiesType0

        d = dict(src_dict)
        declared = d.pop("declared")

        family = d.pop("family")

        manifest = ExtensionManifest.from_dict(d.pop("manifest"))

        name = d.pop("name")

        tier = d.pop("tier")

        def _parse_capabilities(data: object) -> Union["ExtensionOutCapabilitiesType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                capabilities_type_0 = ExtensionOutCapabilitiesType0.from_dict(data)

                return capabilities_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ExtensionOutCapabilitiesType0", None, Unset], data)

        capabilities = _parse_capabilities(d.pop("capabilities", UNSET))

        enabled = d.pop("enabled", UNSET)

        def _parse_health(data: object) -> Union[ExtensionOutHealthType0, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                health_type_0 = ExtensionOutHealthType0(data)

                return health_type_0
            except:  # noqa: E722
                pass
            return cast(Union[ExtensionOutHealthType0, None, Unset], data)

        health = _parse_health(d.pop("health", UNSET))

        def _parse_plugin(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        plugin = _parse_plugin(d.pop("plugin", UNSET))

        extension_out = cls(
            declared=declared,
            family=family,
            manifest=manifest,
            name=name,
            tier=tier,
            capabilities=capabilities,
            enabled=enabled,
            health=health,
            plugin=plugin,
        )

        extension_out.additional_properties = d
        return extension_out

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
