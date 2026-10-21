from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.inspect_request_mode import InspectRequestMode
from ..types import UNSET, Unset

T = TypeVar("T", bound="InspectRequest")


@_attrs_define
class InspectRequest:
    """
    Attributes:
        data_base64 (Union[None, Unset, str]):
        gallery (Union[None, Unset, str]):
        mode (Union[Unset, InspectRequestMode]):  Default: InspectRequestMode.INSTALL.
        registry (Union[None, Unset, str]):
        url (Union[None, Unset, str]):
        workspace (Union[None, Unset, str]):
    """

    data_base64: Union[None, Unset, str] = UNSET
    gallery: Union[None, Unset, str] = UNSET
    mode: Union[Unset, InspectRequestMode] = InspectRequestMode.INSTALL
    registry: Union[None, Unset, str] = UNSET
    url: Union[None, Unset, str] = UNSET
    workspace: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data_base64: Union[None, Unset, str]
        if isinstance(self.data_base64, Unset):
            data_base64 = UNSET
        else:
            data_base64 = self.data_base64

        gallery: Union[None, Unset, str]
        if isinstance(self.gallery, Unset):
            gallery = UNSET
        else:
            gallery = self.gallery

        mode: Union[Unset, str] = UNSET
        if not isinstance(self.mode, Unset):
            mode = self.mode.value

        registry: Union[None, Unset, str]
        if isinstance(self.registry, Unset):
            registry = UNSET
        else:
            registry = self.registry

        url: Union[None, Unset, str]
        if isinstance(self.url, Unset):
            url = UNSET
        else:
            url = self.url

        workspace: Union[None, Unset, str]
        if isinstance(self.workspace, Unset):
            workspace = UNSET
        else:
            workspace = self.workspace

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if data_base64 is not UNSET:
            field_dict["data_base64"] = data_base64
        if gallery is not UNSET:
            field_dict["gallery"] = gallery
        if mode is not UNSET:
            field_dict["mode"] = mode
        if registry is not UNSET:
            field_dict["registry"] = registry
        if url is not UNSET:
            field_dict["url"] = url
        if workspace is not UNSET:
            field_dict["workspace"] = workspace

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_data_base64(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        data_base64 = _parse_data_base64(d.pop("data_base64", UNSET))

        def _parse_gallery(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        gallery = _parse_gallery(d.pop("gallery", UNSET))

        _mode = d.pop("mode", UNSET)
        mode: Union[Unset, InspectRequestMode]
        if isinstance(_mode, Unset):
            mode = UNSET
        else:
            mode = InspectRequestMode(_mode)

        def _parse_registry(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        registry = _parse_registry(d.pop("registry", UNSET))

        def _parse_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        url = _parse_url(d.pop("url", UNSET))

        def _parse_workspace(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        workspace = _parse_workspace(d.pop("workspace", UNSET))

        inspect_request = cls(
            data_base64=data_base64,
            gallery=gallery,
            mode=mode,
            registry=registry,
            url=url,
            workspace=workspace,
        )

        inspect_request.additional_properties = d
        return inspect_request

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
