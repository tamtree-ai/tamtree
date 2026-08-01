from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.connector_patch_options_type_0 import ConnectorPatchOptionsType0


T = TypeVar("T", bound="ConnectorPatch")


@_attrs_define
class ConnectorPatch:
    """Every field optional: the UI's enable/disable toggle should not have to
    resend an endpoint it never showed in full.

        Attributes:
            credential_id (Union[None, Unset, str]):
            enabled (Union[None, Unset, bool]):
            endpoint (Union[None, Unset, str]):
            export_content (Union[None, Unset, bool]):
            name (Union[None, Unset, str]):
            options (Union['ConnectorPatchOptionsType0', None, Unset]):
    """

    credential_id: Union[None, Unset, str] = UNSET
    enabled: Union[None, Unset, bool] = UNSET
    endpoint: Union[None, Unset, str] = UNSET
    export_content: Union[None, Unset, bool] = UNSET
    name: Union[None, Unset, str] = UNSET
    options: Union["ConnectorPatchOptionsType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.connector_patch_options_type_0 import ConnectorPatchOptionsType0

        credential_id: Union[None, Unset, str]
        if isinstance(self.credential_id, Unset):
            credential_id = UNSET
        else:
            credential_id = self.credential_id

        enabled: Union[None, Unset, bool]
        if isinstance(self.enabled, Unset):
            enabled = UNSET
        else:
            enabled = self.enabled

        endpoint: Union[None, Unset, str]
        if isinstance(self.endpoint, Unset):
            endpoint = UNSET
        else:
            endpoint = self.endpoint

        export_content: Union[None, Unset, bool]
        if isinstance(self.export_content, Unset):
            export_content = UNSET
        else:
            export_content = self.export_content

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        options: Union[None, Unset, dict[str, Any]]
        if isinstance(self.options, Unset):
            options = UNSET
        elif isinstance(self.options, ConnectorPatchOptionsType0):
            options = self.options.to_dict()
        else:
            options = self.options

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if credential_id is not UNSET:
            field_dict["credential_id"] = credential_id
        if enabled is not UNSET:
            field_dict["enabled"] = enabled
        if endpoint is not UNSET:
            field_dict["endpoint"] = endpoint
        if export_content is not UNSET:
            field_dict["export_content"] = export_content
        if name is not UNSET:
            field_dict["name"] = name
        if options is not UNSET:
            field_dict["options"] = options

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.connector_patch_options_type_0 import ConnectorPatchOptionsType0

        d = dict(src_dict)

        def _parse_credential_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        credential_id = _parse_credential_id(d.pop("credential_id", UNSET))

        def _parse_enabled(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        enabled = _parse_enabled(d.pop("enabled", UNSET))

        def _parse_endpoint(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        endpoint = _parse_endpoint(d.pop("endpoint", UNSET))

        def _parse_export_content(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        export_content = _parse_export_content(d.pop("export_content", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_options(data: object) -> Union["ConnectorPatchOptionsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                options_type_0 = ConnectorPatchOptionsType0.from_dict(data)

                return options_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ConnectorPatchOptionsType0", None, Unset], data)

        options = _parse_options(d.pop("options", UNSET))

        connector_patch = cls(
            credential_id=credential_id,
            enabled=enabled,
            endpoint=endpoint,
            export_content=export_content,
            name=name,
            options=options,
        )

        connector_patch.additional_properties = d
        return connector_patch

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
