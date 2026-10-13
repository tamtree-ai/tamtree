from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.credential_field_spec import CredentialFieldSpec
    from ..models.credential_setup_step import CredentialSetupStep


T = TypeVar("T", bound="CredentialTypeSpec")


@_attrs_define
class CredentialTypeSpec:
    """What a credential of this type asks the user for (§7).

    `extra="forbid"` so a typo in a contributed spec is refused at boot rather
    than silently dropping a field the author expected to be collected.

        Attributes:
            auth_kind (str):
            description (str):
            display_name (str):
            type_ (str):
            client_id_param (Union[Unset, str]):  Default: 'client_id'.
            fields (Union[Unset, list['CredentialFieldSpec']]):
            icon (Union[None, Unset, str]):
            setup (Union[None, Unset, list['CredentialSetupStep']]):
            test_url_field (Union[None, Unset, str]):
    """

    auth_kind: str
    description: str
    display_name: str
    type_: str
    client_id_param: Union[Unset, str] = "client_id"
    fields: Union[Unset, list["CredentialFieldSpec"]] = UNSET
    icon: Union[None, Unset, str] = UNSET
    setup: Union[None, Unset, list["CredentialSetupStep"]] = UNSET
    test_url_field: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        auth_kind = self.auth_kind

        description = self.description

        display_name = self.display_name

        type_ = self.type_

        client_id_param = self.client_id_param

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

        setup: Union[None, Unset, list[dict[str, Any]]]
        if isinstance(self.setup, Unset):
            setup = UNSET
        elif isinstance(self.setup, list):
            setup = []
            for setup_type_0_item_data in self.setup:
                setup_type_0_item = setup_type_0_item_data.to_dict()
                setup.append(setup_type_0_item)

        else:
            setup = self.setup

        test_url_field: Union[None, Unset, str]
        if isinstance(self.test_url_field, Unset):
            test_url_field = UNSET
        else:
            test_url_field = self.test_url_field

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "auth_kind": auth_kind,
                "description": description,
                "display_name": display_name,
                "type": type_,
            }
        )
        if client_id_param is not UNSET:
            field_dict["client_id_param"] = client_id_param
        if fields is not UNSET:
            field_dict["fields"] = fields
        if icon is not UNSET:
            field_dict["icon"] = icon
        if setup is not UNSET:
            field_dict["setup"] = setup
        if test_url_field is not UNSET:
            field_dict["test_url_field"] = test_url_field

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.credential_field_spec import CredentialFieldSpec
        from ..models.credential_setup_step import CredentialSetupStep

        d = dict(src_dict)
        auth_kind = d.pop("auth_kind")

        description = d.pop("description")

        display_name = d.pop("display_name")

        type_ = d.pop("type")

        client_id_param = d.pop("client_id_param", UNSET)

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

        def _parse_setup(data: object) -> Union[None, Unset, list["CredentialSetupStep"]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                setup_type_0 = []
                _setup_type_0 = data
                for setup_type_0_item_data in _setup_type_0:
                    setup_type_0_item = CredentialSetupStep.from_dict(setup_type_0_item_data)

                    setup_type_0.append(setup_type_0_item)

                return setup_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["CredentialSetupStep"]], data)

        setup = _parse_setup(d.pop("setup", UNSET))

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
            client_id_param=client_id_param,
            fields=fields,
            icon=icon,
            setup=setup,
            test_url_field=test_url_field,
        )

        return credential_type_spec
