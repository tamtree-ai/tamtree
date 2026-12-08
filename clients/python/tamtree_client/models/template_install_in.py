from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.template_install_in_mode import TemplateInstallInMode
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.template_install_in_bindings import TemplateInstallInBindings
    from ..models.template_install_in_models import TemplateInstallInModels


T = TypeVar("T", bound="TemplateInstallIn")


@_attrs_define
class TemplateInstallIn:
    """Exactly one source (`gallery`, `url`, `data_base64`, `workspace` or
    `registry`). `bindings` maps each credential slot to a credential that
    already exists here — no secret ever travels in this body.

        Attributes:
            acknowledged_grants (Union[Unset, bool]):  Default: False.
            bindings (Union[Unset, TemplateInstallInBindings]):
            data_base64 (Union[None, Unset, str]):
            gallery (Union[None, Unset, str]):
            mode (Union[Unset, TemplateInstallInMode]):  Default: TemplateInstallInMode.INSTALL.
            models (Union[Unset, TemplateInstallInModels]):
            registry (Union[None, Unset, str]):
            url (Union[None, Unset, str]):
            workspace (Union[None, Unset, str]):
    """

    acknowledged_grants: Union[Unset, bool] = False
    bindings: Union[Unset, "TemplateInstallInBindings"] = UNSET
    data_base64: Union[None, Unset, str] = UNSET
    gallery: Union[None, Unset, str] = UNSET
    mode: Union[Unset, TemplateInstallInMode] = TemplateInstallInMode.INSTALL
    models: Union[Unset, "TemplateInstallInModels"] = UNSET
    registry: Union[None, Unset, str] = UNSET
    url: Union[None, Unset, str] = UNSET
    workspace: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        acknowledged_grants = self.acknowledged_grants

        bindings: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.bindings, Unset):
            bindings = self.bindings.to_dict()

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

        field_dict.update({})
        if acknowledged_grants is not UNSET:
            field_dict["acknowledged_grants"] = acknowledged_grants
        if bindings is not UNSET:
            field_dict["bindings"] = bindings
        if data_base64 is not UNSET:
            field_dict["data_base64"] = data_base64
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
        from ..models.template_install_in_bindings import TemplateInstallInBindings
        from ..models.template_install_in_models import TemplateInstallInModels

        d = dict(src_dict)
        acknowledged_grants = d.pop("acknowledged_grants", UNSET)

        _bindings = d.pop("bindings", UNSET)
        bindings: Union[Unset, TemplateInstallInBindings]
        if isinstance(_bindings, Unset):
            bindings = UNSET
        else:
            bindings = TemplateInstallInBindings.from_dict(_bindings)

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
        mode: Union[Unset, TemplateInstallInMode]
        if isinstance(_mode, Unset):
            mode = UNSET
        else:
            mode = TemplateInstallInMode(_mode)

        _models = d.pop("models", UNSET)
        models: Union[Unset, TemplateInstallInModels]
        if isinstance(_models, Unset):
            models = UNSET
        else:
            models = TemplateInstallInModels.from_dict(_models)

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

        template_install_in = cls(
            acknowledged_grants=acknowledged_grants,
            bindings=bindings,
            data_base64=data_base64,
            gallery=gallery,
            mode=mode,
            models=models,
            registry=registry,
            url=url,
            workspace=workspace,
        )

        return template_install_in
