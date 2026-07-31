import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.connector_out_options import ConnectorOutOptions


T = TypeVar("T", bound="ConnectorOut")


@_attrs_define
class ConnectorOut:
    """
    Attributes:
        created_at (datetime.datetime):
        credential_id (Union[None, str]):
        enabled (bool):
        endpoint_host (str):
        export_content (bool):
        id (str):
        name (str):
        options (ConnectorOutOptions):
        preset (str):
        preset_display_name (str):
        updated_at (datetime.datetime):
    """

    created_at: datetime.datetime
    credential_id: Union[None, str]
    enabled: bool
    endpoint_host: str
    export_content: bool
    id: str
    name: str
    options: "ConnectorOutOptions"
    preset: str
    preset_display_name: str
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        credential_id: Union[None, str]
        credential_id = self.credential_id

        enabled = self.enabled

        endpoint_host = self.endpoint_host

        export_content = self.export_content

        id = self.id

        name = self.name

        options = self.options.to_dict()

        preset = self.preset

        preset_display_name = self.preset_display_name

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "credential_id": credential_id,
                "enabled": enabled,
                "endpoint_host": endpoint_host,
                "export_content": export_content,
                "id": id,
                "name": name,
                "options": options,
                "preset": preset,
                "preset_display_name": preset_display_name,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.connector_out_options import ConnectorOutOptions

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        def _parse_credential_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        credential_id = _parse_credential_id(d.pop("credential_id"))

        enabled = d.pop("enabled")

        endpoint_host = d.pop("endpoint_host")

        export_content = d.pop("export_content")

        id = d.pop("id")

        name = d.pop("name")

        options = ConnectorOutOptions.from_dict(d.pop("options"))

        preset = d.pop("preset")

        preset_display_name = d.pop("preset_display_name")

        updated_at = isoparse(d.pop("updated_at"))

        connector_out = cls(
            created_at=created_at,
            credential_id=credential_id,
            enabled=enabled,
            endpoint_host=endpoint_host,
            export_content=export_content,
            id=id,
            name=name,
            options=options,
            preset=preset,
            preset_display_name=preset_display_name,
            updated_at=updated_at,
        )

        connector_out.additional_properties = d
        return connector_out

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
