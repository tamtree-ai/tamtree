from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.api_key_identity_out import ApiKeyIdentityOut
    from ..models.api_key_scope_held_out import ApiKeyScopeHeldOut


T = TypeVar("T", bound="ApiKeySelfOut")


@_attrs_define
class ApiKeySelfOut:
    """
    Attributes:
        key (ApiKeyIdentityOut): The calling key itself. Never its token or hash.
        scopes (list['ApiKeyScopeHeldOut']):
        workspace_id (str):
    """

    key: "ApiKeyIdentityOut"
    scopes: list["ApiKeyScopeHeldOut"]
    workspace_id: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        key = self.key.to_dict()

        scopes = []
        for scopes_item_data in self.scopes:
            scopes_item = scopes_item_data.to_dict()
            scopes.append(scopes_item)

        workspace_id = self.workspace_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "key": key,
                "scopes": scopes,
                "workspace_id": workspace_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.api_key_identity_out import ApiKeyIdentityOut
        from ..models.api_key_scope_held_out import ApiKeyScopeHeldOut

        d = dict(src_dict)
        key = ApiKeyIdentityOut.from_dict(d.pop("key"))

        scopes = []
        _scopes = d.pop("scopes")
        for scopes_item_data in _scopes:
            scopes_item = ApiKeyScopeHeldOut.from_dict(scopes_item_data)

            scopes.append(scopes_item)

        workspace_id = d.pop("workspace_id")

        api_key_self_out = cls(
            key=key,
            scopes=scopes,
            workspace_id=workspace_id,
        )

        api_key_self_out.additional_properties = d
        return api_key_self_out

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
