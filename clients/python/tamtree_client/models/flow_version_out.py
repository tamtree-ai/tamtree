import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.flow_version_out_status import FlowVersionOutStatus
from ..types import UNSET, Unset

T = TypeVar("T", bound="FlowVersionOut")


@_attrs_define
class FlowVersionOut:
    """One immutable `flow_versions` row, as the version-history view sees it
    (P9.1). `active` marks the row `flows.active_version_id` points at.

        Attributes:
            active (bool):
            created_at (datetime.datetime):
            published_at (datetime.datetime):
            status (FlowVersionOutStatus):
            version (int):
            eval_score (Union[None, Unset, float]):
            note (Union[None, Unset, str]):
            published_by (Union[None, Unset, str]):
            published_by_name (Union[None, Unset, str]):
    """

    active: bool
    created_at: datetime.datetime
    published_at: datetime.datetime
    status: FlowVersionOutStatus
    version: int
    eval_score: Union[None, Unset, float] = UNSET
    note: Union[None, Unset, str] = UNSET
    published_by: Union[None, Unset, str] = UNSET
    published_by_name: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        active = self.active

        created_at = self.created_at.isoformat()

        published_at = self.published_at.isoformat()

        status = self.status.value

        version = self.version

        eval_score: Union[None, Unset, float]
        if isinstance(self.eval_score, Unset):
            eval_score = UNSET
        else:
            eval_score = self.eval_score

        note: Union[None, Unset, str]
        if isinstance(self.note, Unset):
            note = UNSET
        else:
            note = self.note

        published_by: Union[None, Unset, str]
        if isinstance(self.published_by, Unset):
            published_by = UNSET
        else:
            published_by = self.published_by

        published_by_name: Union[None, Unset, str]
        if isinstance(self.published_by_name, Unset):
            published_by_name = UNSET
        else:
            published_by_name = self.published_by_name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "active": active,
                "created_at": created_at,
                "published_at": published_at,
                "status": status,
                "version": version,
            }
        )
        if eval_score is not UNSET:
            field_dict["eval_score"] = eval_score
        if note is not UNSET:
            field_dict["note"] = note
        if published_by is not UNSET:
            field_dict["published_by"] = published_by
        if published_by_name is not UNSET:
            field_dict["published_by_name"] = published_by_name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        active = d.pop("active")

        created_at = isoparse(d.pop("created_at"))

        published_at = isoparse(d.pop("published_at"))

        status = FlowVersionOutStatus(d.pop("status"))

        version = d.pop("version")

        def _parse_eval_score(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        eval_score = _parse_eval_score(d.pop("eval_score", UNSET))

        def _parse_note(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        note = _parse_note(d.pop("note", UNSET))

        def _parse_published_by(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        published_by = _parse_published_by(d.pop("published_by", UNSET))

        def _parse_published_by_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        published_by_name = _parse_published_by_name(d.pop("published_by_name", UNSET))

        flow_version_out = cls(
            active=active,
            created_at=created_at,
            published_at=published_at,
            status=status,
            version=version,
            eval_score=eval_score,
            note=note,
            published_by=published_by,
            published_by_name=published_by_name,
        )

        flow_version_out.additional_properties = d
        return flow_version_out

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
