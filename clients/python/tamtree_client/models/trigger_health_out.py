import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="TriggerHealthOut")


@_attrs_define
class TriggerHealthOut:
    """One registered trigger's health (P12.2 TR10e): how its last fire went,
    how many it has had, and — for the time-based kinds — when the next one is
    due. `last_sample` is the first item of the last successful fire; it also
    feeds the P10.19 data pills, so node-1 can offer real fields.

    `next_fire_at` is None whenever Temporal cannot be asked: the health
    surface degrades to "not known", never to an error (I8).

        Attributes:
            enabled (bool):
            kind (str):
            trigger_id (str):
            filtered_count (Union[Unset, int]):  Default: 0.
            fired_count (Union[Unset, int]):  Default: 0.
            last_error (Union[None, Unset, str]):
            last_fire_at (Union[None, Unset, datetime.datetime]):
            last_sample (Union[Any, None, Unset]):
            last_status (Union[None, Unset, str]):
            next_fire_at (Union[None, Unset, datetime.datetime]):
            node_id (Union[None, Unset, str]):
    """

    enabled: bool
    kind: str
    trigger_id: str
    filtered_count: Union[Unset, int] = 0
    fired_count: Union[Unset, int] = 0
    last_error: Union[None, Unset, str] = UNSET
    last_fire_at: Union[None, Unset, datetime.datetime] = UNSET
    last_sample: Union[Any, None, Unset] = UNSET
    last_status: Union[None, Unset, str] = UNSET
    next_fire_at: Union[None, Unset, datetime.datetime] = UNSET
    node_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        enabled = self.enabled

        kind = self.kind

        trigger_id = self.trigger_id

        filtered_count = self.filtered_count

        fired_count = self.fired_count

        last_error: Union[None, Unset, str]
        if isinstance(self.last_error, Unset):
            last_error = UNSET
        else:
            last_error = self.last_error

        last_fire_at: Union[None, Unset, str]
        if isinstance(self.last_fire_at, Unset):
            last_fire_at = UNSET
        elif isinstance(self.last_fire_at, datetime.datetime):
            last_fire_at = self.last_fire_at.isoformat()
        else:
            last_fire_at = self.last_fire_at

        last_sample: Union[Any, None, Unset]
        if isinstance(self.last_sample, Unset):
            last_sample = UNSET
        else:
            last_sample = self.last_sample

        last_status: Union[None, Unset, str]
        if isinstance(self.last_status, Unset):
            last_status = UNSET
        else:
            last_status = self.last_status

        next_fire_at: Union[None, Unset, str]
        if isinstance(self.next_fire_at, Unset):
            next_fire_at = UNSET
        elif isinstance(self.next_fire_at, datetime.datetime):
            next_fire_at = self.next_fire_at.isoformat()
        else:
            next_fire_at = self.next_fire_at

        node_id: Union[None, Unset, str]
        if isinstance(self.node_id, Unset):
            node_id = UNSET
        else:
            node_id = self.node_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "enabled": enabled,
                "kind": kind,
                "trigger_id": trigger_id,
            }
        )
        if filtered_count is not UNSET:
            field_dict["filtered_count"] = filtered_count
        if fired_count is not UNSET:
            field_dict["fired_count"] = fired_count
        if last_error is not UNSET:
            field_dict["last_error"] = last_error
        if last_fire_at is not UNSET:
            field_dict["last_fire_at"] = last_fire_at
        if last_sample is not UNSET:
            field_dict["last_sample"] = last_sample
        if last_status is not UNSET:
            field_dict["last_status"] = last_status
        if next_fire_at is not UNSET:
            field_dict["next_fire_at"] = next_fire_at
        if node_id is not UNSET:
            field_dict["node_id"] = node_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        enabled = d.pop("enabled")

        kind = d.pop("kind")

        trigger_id = d.pop("trigger_id")

        filtered_count = d.pop("filtered_count", UNSET)

        fired_count = d.pop("fired_count", UNSET)

        def _parse_last_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        last_error = _parse_last_error(d.pop("last_error", UNSET))

        def _parse_last_fire_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_fire_at_type_0 = isoparse(data)

                return last_fire_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        last_fire_at = _parse_last_fire_at(d.pop("last_fire_at", UNSET))

        def _parse_last_sample(data: object) -> Union[Any, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[Any, None, Unset], data)

        last_sample = _parse_last_sample(d.pop("last_sample", UNSET))

        def _parse_last_status(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        last_status = _parse_last_status(d.pop("last_status", UNSET))

        def _parse_next_fire_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                next_fire_at_type_0 = isoparse(data)

                return next_fire_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        next_fire_at = _parse_next_fire_at(d.pop("next_fire_at", UNSET))

        def _parse_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        node_id = _parse_node_id(d.pop("node_id", UNSET))

        trigger_health_out = cls(
            enabled=enabled,
            kind=kind,
            trigger_id=trigger_id,
            filtered_count=filtered_count,
            fired_count=fired_count,
            last_error=last_error,
            last_fire_at=last_fire_at,
            last_sample=last_sample,
            last_status=last_status,
            next_fire_at=next_fire_at,
            node_id=node_id,
        )

        trigger_health_out.additional_properties = d
        return trigger_health_out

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
