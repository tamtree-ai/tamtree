import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="TriggerAttentionOut")


@_attrs_define
class TriggerAttentionOut:
    """One enabled trigger currently in error, named by its flow — the payload
    for the workspace-level "needs attention" surface (Runs page). Carries the
    flow name and the already-sanitized `last_error` (LL6) so an owner learns a
    workflow stopped triggering without opening each flow's editor.

        Attributes:
            flow_id (str):
            flow_name (str):
            kind (str):
            trigger_id (str):
            last_error (Union[None, Unset, str]):
            last_fire_at (Union[None, Unset, datetime.datetime]):
            last_status (Union[None, Unset, str]):
            node_id (Union[None, Unset, str]):
    """

    flow_id: str
    flow_name: str
    kind: str
    trigger_id: str
    last_error: Union[None, Unset, str] = UNSET
    last_fire_at: Union[None, Unset, datetime.datetime] = UNSET
    last_status: Union[None, Unset, str] = UNSET
    node_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        flow_id = self.flow_id

        flow_name = self.flow_name

        kind = self.kind

        trigger_id = self.trigger_id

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

        last_status: Union[None, Unset, str]
        if isinstance(self.last_status, Unset):
            last_status = UNSET
        else:
            last_status = self.last_status

        node_id: Union[None, Unset, str]
        if isinstance(self.node_id, Unset):
            node_id = UNSET
        else:
            node_id = self.node_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "flow_id": flow_id,
                "flow_name": flow_name,
                "kind": kind,
                "trigger_id": trigger_id,
            }
        )
        if last_error is not UNSET:
            field_dict["last_error"] = last_error
        if last_fire_at is not UNSET:
            field_dict["last_fire_at"] = last_fire_at
        if last_status is not UNSET:
            field_dict["last_status"] = last_status
        if node_id is not UNSET:
            field_dict["node_id"] = node_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        flow_id = d.pop("flow_id")

        flow_name = d.pop("flow_name")

        kind = d.pop("kind")

        trigger_id = d.pop("trigger_id")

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

        def _parse_last_status(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        last_status = _parse_last_status(d.pop("last_status", UNSET))

        def _parse_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        node_id = _parse_node_id(d.pop("node_id", UNSET))

        trigger_attention_out = cls(
            flow_id=flow_id,
            flow_name=flow_name,
            kind=kind,
            trigger_id=trigger_id,
            last_error=last_error,
            last_fire_at=last_fire_at,
            last_status=last_status,
            node_id=node_id,
        )

        trigger_attention_out.additional_properties = d
        return trigger_attention_out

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
