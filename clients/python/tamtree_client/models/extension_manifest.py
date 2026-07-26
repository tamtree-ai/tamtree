from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.extension_manifest_tier import ExtensionManifestTier
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.credential_requirement import CredentialRequirement
    from ..models.param_field import ParamField


T = TypeVar("T", bound="ExtensionManifest")


@_attrs_define
class ExtensionManifest:
    """What an extension tells the platform about itself (§17.8).

    Attributes:
        display_name (str):
        name (str):
        badges (Union[Unset, list[str]]):
        credentials (Union[Unset, list['CredentialRequirement']]):
        description (Union[Unset, str]):  Default: ''.
        docs_url (Union[None, Unset, str]):
        group_label (Union[None, Unset, str]):
        icon (Union[None, Unset, str]):
        params (Union[Unset, list['ParamField']]):
        supports_probe (Union[Unset, bool]):  Default: False.
        tier (Union[Unset, ExtensionManifestTier]):  Default: ExtensionManifestTier.CODE.
        version (Union[Unset, int]):  Default: 1.
    """

    display_name: str
    name: str
    badges: Union[Unset, list[str]] = UNSET
    credentials: Union[Unset, list["CredentialRequirement"]] = UNSET
    description: Union[Unset, str] = ""
    docs_url: Union[None, Unset, str] = UNSET
    group_label: Union[None, Unset, str] = UNSET
    icon: Union[None, Unset, str] = UNSET
    params: Union[Unset, list["ParamField"]] = UNSET
    supports_probe: Union[Unset, bool] = False
    tier: Union[Unset, ExtensionManifestTier] = ExtensionManifestTier.CODE
    version: Union[Unset, int] = 1

    def to_dict(self) -> dict[str, Any]:
        display_name = self.display_name

        name = self.name

        badges: Union[Unset, list[str]] = UNSET
        if not isinstance(self.badges, Unset):
            badges = self.badges

        credentials: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.credentials, Unset):
            credentials = []
            for credentials_item_data in self.credentials:
                credentials_item = credentials_item_data.to_dict()
                credentials.append(credentials_item)

        description = self.description

        docs_url: Union[None, Unset, str]
        if isinstance(self.docs_url, Unset):
            docs_url = UNSET
        else:
            docs_url = self.docs_url

        group_label: Union[None, Unset, str]
        if isinstance(self.group_label, Unset):
            group_label = UNSET
        else:
            group_label = self.group_label

        icon: Union[None, Unset, str]
        if isinstance(self.icon, Unset):
            icon = UNSET
        else:
            icon = self.icon

        params: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.params, Unset):
            params = []
            for params_item_data in self.params:
                params_item = params_item_data.to_dict()
                params.append(params_item)

        supports_probe = self.supports_probe

        tier: Union[Unset, str] = UNSET
        if not isinstance(self.tier, Unset):
            tier = self.tier.value

        version = self.version

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "display_name": display_name,
                "name": name,
            }
        )
        if badges is not UNSET:
            field_dict["badges"] = badges
        if credentials is not UNSET:
            field_dict["credentials"] = credentials
        if description is not UNSET:
            field_dict["description"] = description
        if docs_url is not UNSET:
            field_dict["docs_url"] = docs_url
        if group_label is not UNSET:
            field_dict["group_label"] = group_label
        if icon is not UNSET:
            field_dict["icon"] = icon
        if params is not UNSET:
            field_dict["params"] = params
        if supports_probe is not UNSET:
            field_dict["supports_probe"] = supports_probe
        if tier is not UNSET:
            field_dict["tier"] = tier
        if version is not UNSET:
            field_dict["version"] = version

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.credential_requirement import CredentialRequirement
        from ..models.param_field import ParamField

        d = dict(src_dict)
        display_name = d.pop("display_name")

        name = d.pop("name")

        badges = cast(list[str], d.pop("badges", UNSET))

        credentials = []
        _credentials = d.pop("credentials", UNSET)
        for credentials_item_data in _credentials or []:
            credentials_item = CredentialRequirement.from_dict(credentials_item_data)

            credentials.append(credentials_item)

        description = d.pop("description", UNSET)

        def _parse_docs_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        docs_url = _parse_docs_url(d.pop("docs_url", UNSET))

        def _parse_group_label(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        group_label = _parse_group_label(d.pop("group_label", UNSET))

        def _parse_icon(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        icon = _parse_icon(d.pop("icon", UNSET))

        params = []
        _params = d.pop("params", UNSET)
        for params_item_data in _params or []:
            params_item = ParamField.from_dict(params_item_data)

            params.append(params_item)

        supports_probe = d.pop("supports_probe", UNSET)

        _tier = d.pop("tier", UNSET)
        tier: Union[Unset, ExtensionManifestTier]
        if isinstance(_tier, Unset):
            tier = UNSET
        else:
            tier = ExtensionManifestTier(_tier)

        version = d.pop("version", UNSET)

        extension_manifest = cls(
            display_name=display_name,
            name=name,
            badges=badges,
            credentials=credentials,
            description=description,
            docs_url=docs_url,
            group_label=group_label,
            icon=icon,
            params=params,
            supports_probe=supports_probe,
            tier=tier,
            version=version,
        )

        return extension_manifest
