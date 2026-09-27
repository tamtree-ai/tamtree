import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.run_event_out_payload import RunEventOutPayload


T = TypeVar("T", bound="RunEventOut")


@_attrs_define
class RunEventOut:
    """One persisted §17.4 trace event (OB-T1). `payload` is the stored event
    as it went out on the live stream, so a replayed run and a live one render
    through the same code. The event union is append-only: a client must
    ignore an `event` it does not recognise rather than fail on it.

        Attributes:
            created_at (datetime.datetime):
            event (str):
            iteration (Union[None, int]):
            member (Union[None, str]):
            payload (RunEventOutPayload):
            seq (int):
            step_id (Union[None, str]):
    """

    created_at: datetime.datetime
    event: str
    iteration: Union[None, int]
    member: Union[None, str]
    payload: "RunEventOutPayload"
    seq: int
    step_id: Union[None, str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        event = self.event

        iteration: Union[None, int]
        iteration = self.iteration

        member: Union[None, str]
        member = self.member

        payload = self.payload.to_dict()

        seq = self.seq

        step_id: Union[None, str]
        step_id = self.step_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "event": event,
                "iteration": iteration,
                "member": member,
                "payload": payload,
                "seq": seq,
                "step_id": step_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.run_event_out_payload import RunEventOutPayload

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        event = d.pop("event")

        def _parse_iteration(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        iteration = _parse_iteration(d.pop("iteration"))

        def _parse_member(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        member = _parse_member(d.pop("member"))

        payload = RunEventOutPayload.from_dict(d.pop("payload"))

        seq = d.pop("seq")

        def _parse_step_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        step_id = _parse_step_id(d.pop("step_id"))

        run_event_out = cls(
            created_at=created_at,
            event=event,
            iteration=iteration,
            member=member,
            payload=payload,
            seq=seq,
            step_id=step_id,
        )

        run_event_out.additional_properties = d
        return run_event_out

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
