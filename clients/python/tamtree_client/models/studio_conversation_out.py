import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.studio_run_out import StudioRunOut
    from ..models.studio_transcript_entry import StudioTranscriptEntry


T = TypeVar("T", bound="StudioConversationOut")


@_attrs_define
class StudioConversationOut:
    """`GET /api/conversations/{id}` (A7): a whole chat to read as one.

    `turns` and `transcript` are one page — the newest `CONVERSATION_PAGE`
    turns before `before_turn`, oldest first — and `next_before_turn` asks
    for the page before it. The totals are over **every** turn. A turn in
    `trimmed_run_ids` has no transcript events left (trace retention, or an
    erasure): its answer may survive in its output, but its messages are gone.

        Attributes:
            conversation_id (str):
            created_at (datetime.datetime):
            end_user_id (Union[None, str]):
            end_user_name (Union[None, str]):
            failed_turns (int):
            flow_id (str):
            flow_name (str):
            last_active_at (datetime.datetime):
            next_before_turn (Union[None, int]):
            tokens_in (int):
            tokens_out (int):
            total_cost_usd (float):
            transcript (list['StudioTranscriptEntry']):
            trimmed_run_ids (list[str]):
            turn_count (int):
            turns (list['StudioRunOut']):
            duration_ms (Union[Unset, int]):  Default: 0.
            metered_steps (Union[Unset, int]):  Default: 0.
            pinned_steps (Union[Unset, int]):  Default: 0.
            preview_untrusted (Union[Unset, bool]):  Default: False.
            step_count (Union[Unset, int]):  Default: 0.
            unpriced_steps (Union[Unset, int]):  Default: 0.
    """

    conversation_id: str
    created_at: datetime.datetime
    end_user_id: Union[None, str]
    end_user_name: Union[None, str]
    failed_turns: int
    flow_id: str
    flow_name: str
    last_active_at: datetime.datetime
    next_before_turn: Union[None, int]
    tokens_in: int
    tokens_out: int
    total_cost_usd: float
    transcript: list["StudioTranscriptEntry"]
    trimmed_run_ids: list[str]
    turn_count: int
    turns: list["StudioRunOut"]
    duration_ms: Union[Unset, int] = 0
    metered_steps: Union[Unset, int] = 0
    pinned_steps: Union[Unset, int] = 0
    preview_untrusted: Union[Unset, bool] = False
    step_count: Union[Unset, int] = 0
    unpriced_steps: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        conversation_id = self.conversation_id

        created_at = self.created_at.isoformat()

        end_user_id: Union[None, str]
        end_user_id = self.end_user_id

        end_user_name: Union[None, str]
        end_user_name = self.end_user_name

        failed_turns = self.failed_turns

        flow_id = self.flow_id

        flow_name = self.flow_name

        last_active_at = self.last_active_at.isoformat()

        next_before_turn: Union[None, int]
        next_before_turn = self.next_before_turn

        tokens_in = self.tokens_in

        tokens_out = self.tokens_out

        total_cost_usd = self.total_cost_usd

        transcript = []
        for transcript_item_data in self.transcript:
            transcript_item = transcript_item_data.to_dict()
            transcript.append(transcript_item)

        trimmed_run_ids = self.trimmed_run_ids

        turn_count = self.turn_count

        turns = []
        for turns_item_data in self.turns:
            turns_item = turns_item_data.to_dict()
            turns.append(turns_item)

        duration_ms = self.duration_ms

        metered_steps = self.metered_steps

        pinned_steps = self.pinned_steps

        preview_untrusted = self.preview_untrusted

        step_count = self.step_count

        unpriced_steps = self.unpriced_steps

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "conversation_id": conversation_id,
                "created_at": created_at,
                "end_user_id": end_user_id,
                "end_user_name": end_user_name,
                "failed_turns": failed_turns,
                "flow_id": flow_id,
                "flow_name": flow_name,
                "last_active_at": last_active_at,
                "next_before_turn": next_before_turn,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "total_cost_usd": total_cost_usd,
                "transcript": transcript,
                "trimmed_run_ids": trimmed_run_ids,
                "turn_count": turn_count,
                "turns": turns,
            }
        )
        if duration_ms is not UNSET:
            field_dict["duration_ms"] = duration_ms
        if metered_steps is not UNSET:
            field_dict["metered_steps"] = metered_steps
        if pinned_steps is not UNSET:
            field_dict["pinned_steps"] = pinned_steps
        if preview_untrusted is not UNSET:
            field_dict["preview_untrusted"] = preview_untrusted
        if step_count is not UNSET:
            field_dict["step_count"] = step_count
        if unpriced_steps is not UNSET:
            field_dict["unpriced_steps"] = unpriced_steps

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.studio_run_out import StudioRunOut
        from ..models.studio_transcript_entry import StudioTranscriptEntry

        d = dict(src_dict)
        conversation_id = d.pop("conversation_id")

        created_at = isoparse(d.pop("created_at"))

        def _parse_end_user_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        end_user_id = _parse_end_user_id(d.pop("end_user_id"))

        def _parse_end_user_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        end_user_name = _parse_end_user_name(d.pop("end_user_name"))

        failed_turns = d.pop("failed_turns")

        flow_id = d.pop("flow_id")

        flow_name = d.pop("flow_name")

        last_active_at = isoparse(d.pop("last_active_at"))

        def _parse_next_before_turn(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        next_before_turn = _parse_next_before_turn(d.pop("next_before_turn"))

        tokens_in = d.pop("tokens_in")

        tokens_out = d.pop("tokens_out")

        total_cost_usd = d.pop("total_cost_usd")

        transcript = []
        _transcript = d.pop("transcript")
        for transcript_item_data in _transcript:
            transcript_item = StudioTranscriptEntry.from_dict(transcript_item_data)

            transcript.append(transcript_item)

        trimmed_run_ids = cast(list[str], d.pop("trimmed_run_ids"))

        turn_count = d.pop("turn_count")

        turns = []
        _turns = d.pop("turns")
        for turns_item_data in _turns:
            turns_item = StudioRunOut.from_dict(turns_item_data)

            turns.append(turns_item)

        duration_ms = d.pop("duration_ms", UNSET)

        metered_steps = d.pop("metered_steps", UNSET)

        pinned_steps = d.pop("pinned_steps", UNSET)

        preview_untrusted = d.pop("preview_untrusted", UNSET)

        step_count = d.pop("step_count", UNSET)

        unpriced_steps = d.pop("unpriced_steps", UNSET)

        studio_conversation_out = cls(
            conversation_id=conversation_id,
            created_at=created_at,
            end_user_id=end_user_id,
            end_user_name=end_user_name,
            failed_turns=failed_turns,
            flow_id=flow_id,
            flow_name=flow_name,
            last_active_at=last_active_at,
            next_before_turn=next_before_turn,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            total_cost_usd=total_cost_usd,
            transcript=transcript,
            trimmed_run_ids=trimmed_run_ids,
            turn_count=turn_count,
            turns=turns,
            duration_ms=duration_ms,
            metered_steps=metered_steps,
            pinned_steps=pinned_steps,
            preview_untrusted=preview_untrusted,
            step_count=step_count,
            unpriced_steps=unpriced_steps,
        )

        studio_conversation_out.additional_properties = d
        return studio_conversation_out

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
