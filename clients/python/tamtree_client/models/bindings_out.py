from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.bindings_out_credentials import BindingsOutCredentials
    from ..models.bindings_out_models import BindingsOutModels


T = TypeVar("T", bound="BindingsOut")


@_attrs_define
class BindingsOut:
    """The slot bindings the latest earlier install of this package chose
    (W2.4), filtered to targets that still exist with the right type.

        Attributes:
            credentials (Union[Unset, BindingsOutCredentials]):
            models (Union[Unset, BindingsOutModels]):
    """

    credentials: Union[Unset, "BindingsOutCredentials"] = UNSET
    models: Union[Unset, "BindingsOutModels"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        credentials: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.credentials, Unset):
            credentials = self.credentials.to_dict()

        models: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.models, Unset):
            models = self.models.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if credentials is not UNSET:
            field_dict["credentials"] = credentials
        if models is not UNSET:
            field_dict["models"] = models

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.bindings_out_credentials import BindingsOutCredentials
        from ..models.bindings_out_models import BindingsOutModels

        d = dict(src_dict)
        _credentials = d.pop("credentials", UNSET)
        credentials: Union[Unset, BindingsOutCredentials]
        if isinstance(_credentials, Unset):
            credentials = UNSET
        else:
            credentials = BindingsOutCredentials.from_dict(_credentials)

        _models = d.pop("models", UNSET)
        models: Union[Unset, BindingsOutModels]
        if isinstance(_models, Unset):
            models = UNSET
        else:
            models = BindingsOutModels.from_dict(_models)

        bindings_out = cls(
            credentials=credentials,
            models=models,
        )

        bindings_out.additional_properties = d
        return bindings_out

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
