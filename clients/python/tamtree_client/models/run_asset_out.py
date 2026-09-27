import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="RunAssetOut")


@_attrs_define
class RunAssetOut:
    """An asset as `/v1` shows it: what an app needs to label and fetch it.
    `run_id` is the run it was listed under — a deduped asset is listed under
    every run that saved it, not only the one that first wrote the bytes.

        Attributes:
            created_at (datetime.datetime):
            id (str):
            kind (str):
            mime_type (str):
            name (str):
            run_id (str):
            size_bytes (int):
    """

    created_at: datetime.datetime
    id: str
    kind: str
    mime_type: str
    name: str
    run_id: str
    size_bytes: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        id = self.id

        kind = self.kind

        mime_type = self.mime_type

        name = self.name

        run_id = self.run_id

        size_bytes = self.size_bytes

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "id": id,
                "kind": kind,
                "mime_type": mime_type,
                "name": name,
                "run_id": run_id,
                "size_bytes": size_bytes,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        kind = d.pop("kind")

        mime_type = d.pop("mime_type")

        name = d.pop("name")

        run_id = d.pop("run_id")

        size_bytes = d.pop("size_bytes")

        run_asset_out = cls(
            created_at=created_at,
            id=id,
            kind=kind,
            mime_type=mime_type,
            name=name,
            run_id=run_id,
            size_bytes=size_bytes,
        )

        run_asset_out.additional_properties = d
        return run_asset_out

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
