from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.import_request_mode import ImportRequestMode
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.import_request_credentials import ImportRequestCredentials
    from ..models.import_request_dispositions import ImportRequestDispositions
    from ..models.import_request_models import ImportRequestModels


T = TypeVar("T", bound="ImportRequest")


@_attrs_define
class ImportRequest:
    """
    Attributes:
        acknowledged_grants (Union[Unset, bool]):  Default: False.
        credentials (Union[Unset, ImportRequestCredentials]):
        data_base64 (Union[None, Unset, str]):
        dispositions (Union[Unset, ImportRequestDispositions]):
        gallery (Union[None, Unset, str]):
        mode (Union[Unset, ImportRequestMode]):  Default: ImportRequestMode.INSTALL.
        models (Union[Unset, ImportRequestModels]):
        registry (Union[None, Unset, str]):
        url (Union[None, Unset, str]):
        workspace (Union[None, Unset, str]):
    """

    acknowledged_grants: Union[Unset, bool] = False
    credentials: Union[Unset, "ImportRequestCredentials"] = UNSET
    data_base64: Union[None, Unset, str] = UNSET
    dispositions: Union[Unset, "ImportRequestDispositions"] = UNSET
    gallery: Union[None, Unset, str] = UNSET
    mode: Union[Unset, ImportRequestMode] = ImportRequestMode.INSTALL
    models: Union[Unset, "ImportRequestModels"] = UNSET
    registry: Union[None, Unset, str] = UNSET
    url: Union[None, Unset, str] = UNSET
    workspace: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        acknowledged_grants = self.acknowledged_grants

        credentials: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.credentials, Unset):
            credentials = self.credentials.to_dict()

        data_base64: Union[None, Unset, str]
        if isinstance(self.data_base64, Unset):
            data_base64 = UNSET
        else:
            data_base64 = self.data_base64

        dispositions: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.dispositions, Unset):
            dispositions = self.dispositions.to_dict()

        gallery: Union[None, Unset, str]
        if isinstance(self.gallery, Unset):
            gallery = UNSET
        else:
            gallery = self.gallery

        mode: Union[Unset, str] = UNSET
        if not isinstance(self.mode, Unset):
            mode = self.mode.value

        models: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.models, Unset):
            models = self.models.to_dict()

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
        if acknowledged_grants is not UNSET:
            field_dict["acknowledged_grants"] = acknowledged_grants
        if credentials is not UNSET:
            field_dict["credentials"] = credentials
        if data_base64 is not UNSET:
            field_dict["data_base64"] = data_base64
        if dispositions is not UNSET:
            field_dict["dispositions"] = dispositions
        if gallery is not UNSET:
            field_dict["gallery"] = gallery
        if mode is not UNSET:
            field_dict["mode"] = mode
        if models is not UNSET:
            field_dict["models"] = models
        if registry is not UNSET:
            field_dict["registry"] = registry
        if url is not UNSET:
            field_dict["url"] = url
        if workspace is not UNSET:
            field_dict["workspace"] = workspace

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.import_request_credentials import ImportRequestCredentials
        from ..models.import_request_dispositions import ImportRequestDispositions
        from ..models.import_request_models import ImportRequestModels

        d = dict(src_dict)
        acknowledged_grants = d.pop("acknowledged_grants", UNSET)

        _credentials = d.pop("credentials", UNSET)
        credentials: Union[Unset, ImportRequestCredentials]
        if isinstance(_credentials, Unset):
            credentials = UNSET
        else:
            credentials = ImportRequestCredentials.from_dict(_credentials)

        def _parse_data_base64(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        data_base64 = _parse_data_base64(d.pop("data_base64", UNSET))

        _dispositions = d.pop("dispositions", UNSET)
        dispositions: Union[Unset, ImportRequestDispositions]
        if isinstance(_dispositions, Unset):
            dispositions = UNSET
        else:
            dispositions = ImportRequestDispositions.from_dict(_dispositions)

        def _parse_gallery(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        gallery = _parse_gallery(d.pop("gallery", UNSET))

        _mode = d.pop("mode", UNSET)
        mode: Union[Unset, ImportRequestMode]
        if isinstance(_mode, Unset):
            mode = UNSET
        else:
            mode = ImportRequestMode(_mode)

        _models = d.pop("models", UNSET)
        models: Union[Unset, ImportRequestModels]
        if isinstance(_models, Unset):
            models = UNSET
        else:
            models = ImportRequestModels.from_dict(_models)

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

        import_request = cls(
            acknowledged_grants=acknowledged_grants,
            credentials=credentials,
            data_base64=data_base64,
            dispositions=dispositions,
            gallery=gallery,
            mode=mode,
            models=models,
            registry=registry,
            url=url,
            workspace=workspace,
        )

        import_request.additional_properties = d
        return import_request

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
