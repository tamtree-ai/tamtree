import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.indexing_health_out_worker import IndexingHealthOutWorker

T = TypeVar("T", bound="IndexingHealthOut")


@_attrs_define
class IndexingHealthOut:
    """Whether anything is polling the ingest queue (knowledge indexing 1.4).

    `online` when both a workflow and an activity poller are attached to
    `tq-heavy`; `offline` when either is missing, which is when a new document
    sits `pending` with nobody to pick it up; `unknown` when this API has no
    Temporal client or could not ask.

        Attributes:
            checked_at (datetime.datetime):
            worker (IndexingHealthOutWorker):
    """

    checked_at: datetime.datetime
    worker: IndexingHealthOutWorker
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        checked_at = self.checked_at.isoformat()

        worker = self.worker.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "checked_at": checked_at,
                "worker": worker,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        checked_at = isoparse(d.pop("checked_at"))

        worker = IndexingHealthOutWorker(d.pop("worker"))

        indexing_health_out = cls(
            checked_at=checked_at,
            worker=worker,
        )

        indexing_health_out.additional_properties = d
        return indexing_health_out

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
