from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.credential_data_patch_data import CredentialDataPatchData


T = TypeVar("T", bound="CredentialDataPatch")


@_attrs_define
class CredentialDataPatch:
    """Fields to merge into the stored data — a setup step saves only its own.

    Attributes:
        data (CredentialDataPatchData):
    """

    data: "CredentialDataPatchData"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = self.data.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "data": data,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.credential_data_patch_data import CredentialDataPatchData

        d = dict(src_dict)
        data = CredentialDataPatchData.from_dict(d.pop("data"))

        credential_data_patch = cls(
            data=data,
        )

        credential_data_patch.additional_properties = d
        return credential_data_patch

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
