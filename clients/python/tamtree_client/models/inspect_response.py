from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.credential_slot_out import CredentialSlotOut
    from ..models.model_slot_out import ModelSlotOut
    from ..models.plugin_requirement_out import PluginRequirementOut
    from ..models.resource_summary import ResourceSummary
    from ..models.security_summary import SecuritySummary


T = TypeVar("T", bound="InspectResponse")


@_attrs_define
class InspectResponse:
    """
    Attributes:
        credentials (list['CredentialSlotOut']):
        description (str):
        models (list['ModelSlotOut']):
        name (str):
        plugins (list['PluginRequirementOut']):
        resources (list['ResourceSummary']):
        security (SecuritySummary): What the importer confirms before installing (§17.9 security pass).
        version (str):
    """

    credentials: list["CredentialSlotOut"]
    description: str
    models: list["ModelSlotOut"]
    name: str
    plugins: list["PluginRequirementOut"]
    resources: list["ResourceSummary"]
    security: "SecuritySummary"
    version: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        credentials = []
        for credentials_item_data in self.credentials:
            credentials_item = credentials_item_data.to_dict()
            credentials.append(credentials_item)

        description = self.description

        models = []
        for models_item_data in self.models:
            models_item = models_item_data.to_dict()
            models.append(models_item)

        name = self.name

        plugins = []
        for plugins_item_data in self.plugins:
            plugins_item = plugins_item_data.to_dict()
            plugins.append(plugins_item)

        resources = []
        for resources_item_data in self.resources:
            resources_item = resources_item_data.to_dict()
            resources.append(resources_item)

        security = self.security.to_dict()

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "credentials": credentials,
                "description": description,
                "models": models,
                "name": name,
                "plugins": plugins,
                "resources": resources,
                "security": security,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.credential_slot_out import CredentialSlotOut
        from ..models.model_slot_out import ModelSlotOut
        from ..models.plugin_requirement_out import PluginRequirementOut
        from ..models.resource_summary import ResourceSummary
        from ..models.security_summary import SecuritySummary

        d = dict(src_dict)
        credentials = []
        _credentials = d.pop("credentials")
        for credentials_item_data in _credentials:
            credentials_item = CredentialSlotOut.from_dict(credentials_item_data)

            credentials.append(credentials_item)

        description = d.pop("description")

        models = []
        _models = d.pop("models")
        for models_item_data in _models:
            models_item = ModelSlotOut.from_dict(models_item_data)

            models.append(models_item)

        name = d.pop("name")

        plugins = []
        _plugins = d.pop("plugins")
        for plugins_item_data in _plugins:
            plugins_item = PluginRequirementOut.from_dict(plugins_item_data)

            plugins.append(plugins_item)

        resources = []
        _resources = d.pop("resources")
        for resources_item_data in _resources:
            resources_item = ResourceSummary.from_dict(resources_item_data)

            resources.append(resources_item)

        security = SecuritySummary.from_dict(d.pop("security"))

        version = d.pop("version")

        inspect_response = cls(
            credentials=credentials,
            description=description,
            models=models,
            name=name,
            plugins=plugins,
            resources=resources,
            security=security,
            version=version,
        )

        inspect_response.additional_properties = d
        return inspect_response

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
