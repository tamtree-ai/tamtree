import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.draft_publish_marker_out_status import DraftPublishMarkerOutStatus

T = TypeVar("T", bound="DraftPublishMarkerOut")


@_attrs_define
class DraftPublishMarkerOut:
    """A publish that falls inside the listed revisions' span, so the list can
    say "Published as v7" between them. Read from `flow_versions`.

        Attributes:
            published_at (datetime.datetime):
            status (DraftPublishMarkerOutStatus):
            version (int):
    """

    published_at: datetime.datetime
    status: DraftPublishMarkerOutStatus
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        published_at = self.published_at.isoformat()

        status = self.status.value

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "published_at": published_at,
                "status": status,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        published_at = isoparse(d.pop("published_at"))

        status = DraftPublishMarkerOutStatus(d.pop("status"))

        version = d.pop("version")

        draft_publish_marker_out = cls(
            published_at=published_at,
            status=status,
            version=version,
        )

        draft_publish_marker_out.additional_properties = d
        return draft_publish_marker_out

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
