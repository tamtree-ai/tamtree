import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="DocumentProgress")


@_attrs_define
class DocumentProgress:
    """Knowledge indexing 4.2: how far a document's ingest has got, for Studio's
    "1,200 / 3,400 passages" and "started 2 min ago". Best-effort, reported by
    the pipeline as it runs; each field is absent until it has been reported.

        Attributes:
            finished_at (Union[None, Unset, datetime.datetime]):
            pieces_done (Union[None, Unset, int]):
            pieces_total (Union[None, Unset, int]):
            started_at (Union[None, Unset, datetime.datetime]):
    """

    finished_at: Union[None, Unset, datetime.datetime] = UNSET
    pieces_done: Union[None, Unset, int] = UNSET
    pieces_total: Union[None, Unset, int] = UNSET
    started_at: Union[None, Unset, datetime.datetime] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        finished_at: Union[None, Unset, str]
        if isinstance(self.finished_at, Unset):
            finished_at = UNSET
        elif isinstance(self.finished_at, datetime.datetime):
            finished_at = self.finished_at.isoformat()
        else:
            finished_at = self.finished_at

        pieces_done: Union[None, Unset, int]
        if isinstance(self.pieces_done, Unset):
            pieces_done = UNSET
        else:
            pieces_done = self.pieces_done

        pieces_total: Union[None, Unset, int]
        if isinstance(self.pieces_total, Unset):
            pieces_total = UNSET
        else:
            pieces_total = self.pieces_total

        started_at: Union[None, Unset, str]
        if isinstance(self.started_at, Unset):
            started_at = UNSET
        elif isinstance(self.started_at, datetime.datetime):
            started_at = self.started_at.isoformat()
        else:
            started_at = self.started_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if finished_at is not UNSET:
            field_dict["finished_at"] = finished_at
        if pieces_done is not UNSET:
            field_dict["pieces_done"] = pieces_done
        if pieces_total is not UNSET:
            field_dict["pieces_total"] = pieces_total
        if started_at is not UNSET:
            field_dict["started_at"] = started_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_finished_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                finished_at_type_0 = isoparse(data)

                return finished_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        finished_at = _parse_finished_at(d.pop("finished_at", UNSET))

        def _parse_pieces_done(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        pieces_done = _parse_pieces_done(d.pop("pieces_done", UNSET))

        def _parse_pieces_total(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        pieces_total = _parse_pieces_total(d.pop("pieces_total", UNSET))

        def _parse_started_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                started_at_type_0 = isoparse(data)

                return started_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        started_at = _parse_started_at(d.pop("started_at", UNSET))

        document_progress = cls(
            finished_at=finished_at,
            pieces_done=pieces_done,
            pieces_total=pieces_total,
            started_at=started_at,
        )

        document_progress.additional_properties = d
        return document_progress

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
