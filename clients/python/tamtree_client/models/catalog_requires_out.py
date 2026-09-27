from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.credential_slot_out import CredentialSlotOut
    from ..models.knowledge_slot_out import KnowledgeSlotOut
    from ..models.mcp_slot_out import McpSlotOut
    from ..models.model_slot_out import ModelSlotOut
    from ..models.plugin_requirement_out import PluginRequirementOut


T = TypeVar("T", bound="CatalogRequiresOut")


@_attrs_define
class CatalogRequiresOut:
    """Mirrors `TemplateRequires` (catalog spec §6 `requires`) — drives
    readiness locally; `tools` is informational and never blocks (§8).

        Attributes:
            credentials (list['CredentialSlotOut']):
            knowledge (list['KnowledgeSlotOut']):
            mcp (list['McpSlotOut']):
            models (list['ModelSlotOut']):
            plugins (list['PluginRequirementOut']):
    """

    credentials: list["CredentialSlotOut"]
    knowledge: list["KnowledgeSlotOut"]
    mcp: list["McpSlotOut"]
    models: list["ModelSlotOut"]
    plugins: list["PluginRequirementOut"]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        credentials = []
        for credentials_item_data in self.credentials:
            credentials_item = credentials_item_data.to_dict()
            credentials.append(credentials_item)

        knowledge = []
        for knowledge_item_data in self.knowledge:
            knowledge_item = knowledge_item_data.to_dict()
            knowledge.append(knowledge_item)

        mcp = []
        for mcp_item_data in self.mcp:
            mcp_item = mcp_item_data.to_dict()
            mcp.append(mcp_item)

        models = []
        for models_item_data in self.models:
            models_item = models_item_data.to_dict()
            models.append(models_item)

        plugins = []
        for plugins_item_data in self.plugins:
            plugins_item = plugins_item_data.to_dict()
            plugins.append(plugins_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "credentials": credentials,
                "knowledge": knowledge,
                "mcp": mcp,
                "models": models,
                "plugins": plugins,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.credential_slot_out import CredentialSlotOut
        from ..models.knowledge_slot_out import KnowledgeSlotOut
        from ..models.mcp_slot_out import McpSlotOut
        from ..models.model_slot_out import ModelSlotOut
        from ..models.plugin_requirement_out import PluginRequirementOut

        d = dict(src_dict)
        credentials = []
        _credentials = d.pop("credentials")
        for credentials_item_data in _credentials:
            credentials_item = CredentialSlotOut.from_dict(credentials_item_data)

            credentials.append(credentials_item)

        knowledge = []
        _knowledge = d.pop("knowledge")
        for knowledge_item_data in _knowledge:
            knowledge_item = KnowledgeSlotOut.from_dict(knowledge_item_data)

            knowledge.append(knowledge_item)

        mcp = []
        _mcp = d.pop("mcp")
        for mcp_item_data in _mcp:
            mcp_item = McpSlotOut.from_dict(mcp_item_data)

            mcp.append(mcp_item)

        models = []
        _models = d.pop("models")
        for models_item_data in _models:
            models_item = ModelSlotOut.from_dict(models_item_data)

            models.append(models_item)

        plugins = []
        _plugins = d.pop("plugins")
        for plugins_item_data in _plugins:
            plugins_item = PluginRequirementOut.from_dict(plugins_item_data)

            plugins.append(plugins_item)

        catalog_requires_out = cls(
            credentials=credentials,
            knowledge=knowledge,
            mcp=mcp,
            models=models,
            plugins=plugins,
        )

        catalog_requires_out.additional_properties = d
        return catalog_requires_out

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
