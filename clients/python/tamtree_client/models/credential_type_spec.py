from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.credential_field_spec import CredentialFieldSpec


T = TypeVar("T", bound="CredentialTypeSpec")


@_attrs_define
class CredentialTypeSpec:
    """
    Attributes:
        auth_kind (str):
        description (str):
        display_name (str):
        type_ (str):
        fields (Union[Unset, list['CredentialFieldSpec']]):
        icon (Union[None, Unset, str]):
        test_url_field (Union[None, Unset, str]):
    """

    auth_kind: str
    description: str
    display_name: str
    type_: str
    fields: Union[Unset, list["CredentialFieldSpec"]] = UNSET
    icon: Union[None, Unset, str] = UNSET
    test_url_field: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        auth_kind = self.auth_kind

        description = self.description

        display_name = self.display_name

        type_ = self.type_

        fields: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.fields, Unset):
            fields = []
            for fields_item_data in self.fields:
                fields_item = fields_item_data.to_dict()
                fields.append(fields_item)

        icon: Union[None, Unset, str]
        if isinstance(self.icon, Unset):
            icon = UNSET
        else:
            icon = self.icon

        test_url_field: Union[None, Unset, str]
        if isinstance(self.test_url_field, Unset):
            test_url_field = UNSET
        else:
            test_url_field = self.test_url_field

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "auth_kind": auth_kind,
                "description": description,
                "display_name": display_name,
                "type": type_,
            }
        )
        if fields is not UNSET:
            field_dict["fields"] = fields
        if icon is not UNSET:
            field_dict["icon"] = icon
        if test_url_field is not UNSET:
            field_dict["test_url_field"] = test_url_field

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.credential_field_spec import CredentialFieldSpec

        d = dict(src_dict)
        auth_kind = d.pop("auth_kind")

        description = d.pop("description")

        display_name = d.pop("display_name")

        type_ = d.pop("type")

        fields = []
        _fields = d.pop("fields", UNSET)
        for fields_item_data in _fields or []:
            fields_item = CredentialFieldSpec.from_dict(fields_item_data)

            fields.append(fields_item)

        def _parse_icon(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        icon = _parse_icon(d.pop("icon", UNSET))

        def _parse_test_url_field(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        test_url_field = _parse_test_url_field(d.pop("test_url_field", UNSET))

        credential_type_spec = cls(
            auth_kind=auth_kind,
            description=description,
            display_name=display_name,
            type_=type_,
            fields=fields,
            icon=icon,
            test_url_field=test_url_field,
        )

        credential_type_spec.additional_properties = d
        return credential_type_spec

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
