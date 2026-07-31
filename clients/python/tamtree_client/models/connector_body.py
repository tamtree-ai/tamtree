from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.connector_body_options import ConnectorBodyOptions


T = TypeVar("T", bound="ConnectorBody")


@_attrs_define
class ConnectorBody:
    """
    Attributes:
        name (str):
        preset (str):
        credential_id (Union[None, Unset, str]):
        enabled (Union[Unset, bool]):  Default: True.
        endpoint (Union[Unset, str]):  Default: ''.
        export_content (Union[Unset, bool]):  Default: False.
        options (Union[Unset, ConnectorBodyOptions]):
    """

    name: str
    preset: str
    credential_id: Union[None, Unset, str] = UNSET
    enabled: Union[Unset, bool] = True
    endpoint: Union[Unset, str] = ""
    export_content: Union[Unset, bool] = False
    options: Union[Unset, "ConnectorBodyOptions"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        preset = self.preset

        credential_id: Union[None, Unset, str]
        if isinstance(self.credential_id, Unset):
            credential_id = UNSET
        else:
            credential_id = self.credential_id

        enabled = self.enabled

        endpoint = self.endpoint

        export_content = self.export_content

        options: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.options, Unset):
            options = self.options.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "preset": preset,
            }
        )
        if credential_id is not UNSET:
            field_dict["credential_id"] = credential_id
        if enabled is not UNSET:
            field_dict["enabled"] = enabled
        if endpoint is not UNSET:
            field_dict["endpoint"] = endpoint
        if export_content is not UNSET:
            field_dict["export_content"] = export_content
        if options is not UNSET:
            field_dict["options"] = options

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.connector_body_options import ConnectorBodyOptions

        d = dict(src_dict)
        name = d.pop("name")

        preset = d.pop("preset")

        def _parse_credential_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        credential_id = _parse_credential_id(d.pop("credential_id", UNSET))

        enabled = d.pop("enabled", UNSET)

        endpoint = d.pop("endpoint", UNSET)

        export_content = d.pop("export_content", UNSET)

        _options = d.pop("options", UNSET)
        options: Union[Unset, ConnectorBodyOptions]
        if isinstance(_options, Unset):
            options = UNSET
        else:
            options = ConnectorBodyOptions.from_dict(_options)

        connector_body = cls(
            name=name,
            preset=preset,
            credential_id=credential_id,
            enabled=enabled,
            endpoint=endpoint,
            export_content=export_content,
            options=options,
        )

        connector_body.additional_properties = d
        return connector_body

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
