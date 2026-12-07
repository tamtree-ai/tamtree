import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="RebuildOut")


@_attrs_define
class RebuildOut:
    """Knowledge indexing 2.3: a rebuild in progress — the generation being
    built, on which settings, and how many documents are in it.

        Attributes:
            connection_id (Union[None, str]):
            done (int):
            embed_profile (str):
            failed (int):
            generation (int):
            metric (str):
            pending (int):
            started_at (datetime.datetime):
            total (int):
    """

    connection_id: Union[None, str]
    done: int
    embed_profile: str
    failed: int
    generation: int
    metric: str
    pending: int
    started_at: datetime.datetime
    total: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        connection_id: Union[None, str]
        connection_id = self.connection_id

        done = self.done

        embed_profile = self.embed_profile

        failed = self.failed

        generation = self.generation

        metric = self.metric

        pending = self.pending

        started_at = self.started_at.isoformat()

        total = self.total

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "connection_id": connection_id,
                "done": done,
                "embed_profile": embed_profile,
                "failed": failed,
                "generation": generation,
                "metric": metric,
                "pending": pending,
                "started_at": started_at,
                "total": total,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_connection_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        connection_id = _parse_connection_id(d.pop("connection_id"))

        done = d.pop("done")

        embed_profile = d.pop("embed_profile")

        failed = d.pop("failed")

        generation = d.pop("generation")

        metric = d.pop("metric")

        pending = d.pop("pending")

        started_at = isoparse(d.pop("started_at"))

        total = d.pop("total")

        rebuild_out = cls(
            connection_id=connection_id,
            done=done,
            embed_profile=embed_profile,
            failed=failed,
            generation=generation,
            metric=metric,
            pending=pending,
            started_at=started_at,
            total=total,
        )

        rebuild_out.additional_properties = d
        return rebuild_out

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
