from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.grant_addition_out import GrantAdditionOut
    from ..models.grant_credential_out import GrantCredentialOut
    from ..models.grant_endpoint_out import GrantEndpointOut


T = TypeVar("T", bound="GrantsOut")


@_attrs_define
class GrantsOut:
    """What installing this package lets it do (H9/D-H7).

    Derived server-side from the package's *validated* specs — the same objects
    the runtime executes — never from anything the publisher wrote in prose. A
    package cannot understate its own reach because it is not asked to state it.

        Attributes:
            adds (Union[Unset, list['GrantAdditionOut']]):
            credentials (Union[Unset, list['GrantCredentialOut']]):
            endpoints (Union[Unset, list['GrantEndpointOut']]):
            settings (Union[Unset, list[str]]):
    """

    adds: Union[Unset, list["GrantAdditionOut"]] = UNSET
    credentials: Union[Unset, list["GrantCredentialOut"]] = UNSET
    endpoints: Union[Unset, list["GrantEndpointOut"]] = UNSET
    settings: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        adds: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.adds, Unset):
            adds = []
            for adds_item_data in self.adds:
                adds_item = adds_item_data.to_dict()
                adds.append(adds_item)

        credentials: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.credentials, Unset):
            credentials = []
            for credentials_item_data in self.credentials:
                credentials_item = credentials_item_data.to_dict()
                credentials.append(credentials_item)

        endpoints: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.endpoints, Unset):
            endpoints = []
            for endpoints_item_data in self.endpoints:
                endpoints_item = endpoints_item_data.to_dict()
                endpoints.append(endpoints_item)

        settings: Union[Unset, list[str]] = UNSET
        if not isinstance(self.settings, Unset):
            settings = self.settings

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if adds is not UNSET:
            field_dict["adds"] = adds
        if credentials is not UNSET:
            field_dict["credentials"] = credentials
        if endpoints is not UNSET:
            field_dict["endpoints"] = endpoints
        if settings is not UNSET:
            field_dict["settings"] = settings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.grant_addition_out import GrantAdditionOut
        from ..models.grant_credential_out import GrantCredentialOut
        from ..models.grant_endpoint_out import GrantEndpointOut

        d = dict(src_dict)
        adds = []
        _adds = d.pop("adds", UNSET)
        for adds_item_data in _adds or []:
            adds_item = GrantAdditionOut.from_dict(adds_item_data)

            adds.append(adds_item)

        credentials = []
        _credentials = d.pop("credentials", UNSET)
        for credentials_item_data in _credentials or []:
            credentials_item = GrantCredentialOut.from_dict(credentials_item_data)

            credentials.append(credentials_item)

        endpoints = []
        _endpoints = d.pop("endpoints", UNSET)
        for endpoints_item_data in _endpoints or []:
            endpoints_item = GrantEndpointOut.from_dict(endpoints_item_data)

            endpoints.append(endpoints_item)

        settings = cast(list[str], d.pop("settings", UNSET))

        grants_out = cls(
            adds=adds,
            credentials=credentials,
            endpoints=endpoints,
            settings=settings,
        )

        grants_out.additional_properties = d
        return grants_out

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
