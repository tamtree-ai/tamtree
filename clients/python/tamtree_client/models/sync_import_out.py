from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.sync_import_out_created import SyncImportOutCreated
    from ..models.sync_import_out_updated import SyncImportOutUpdated


T = TypeVar("T", bound="SyncImportOut")


@_attrs_define
class SyncImportOut:
    """
    Attributes:
        created (SyncImportOutCreated):
        updated (SyncImportOutUpdated):
    """

    created: "SyncImportOutCreated"
    updated: "SyncImportOutUpdated"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created = self.created.to_dict()

        updated = self.updated.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created": created,
                "updated": updated,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.sync_import_out_created import SyncImportOutCreated
        from ..models.sync_import_out_updated import SyncImportOutUpdated

        d = dict(src_dict)
        created = SyncImportOutCreated.from_dict(d.pop("created"))

        updated = SyncImportOutUpdated.from_dict(d.pop("updated"))

        sync_import_out = cls(
            created=created,
            updated=updated,
        )

        sync_import_out.additional_properties = d
        return sync_import_out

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
