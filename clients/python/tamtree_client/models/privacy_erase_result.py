from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PrivacyEraseResult")


@_attrs_define
class PrivacyEraseResult:
    """
    Attributes:
        assets_deleted (int):
        conversations_deleted (int):
        end_user_id (str):
        feedback_deleted (int):
        kb_documents_deleted (int):
        memories_deleted (int):
        runs_deleted (int):
        thread_erase_dispatched (bool):
        threads_dispatched (int):
        trace_events_deleted (int):
        kb_documents_pending (Union[Unset, list[str]]):
        kb_partial (Union[Unset, bool]):  Default: False.
    """

    assets_deleted: int
    conversations_deleted: int
    end_user_id: str
    feedback_deleted: int
    kb_documents_deleted: int
    memories_deleted: int
    runs_deleted: int
    thread_erase_dispatched: bool
    threads_dispatched: int
    trace_events_deleted: int
    kb_documents_pending: Union[Unset, list[str]] = UNSET
    kb_partial: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        assets_deleted = self.assets_deleted

        conversations_deleted = self.conversations_deleted

        end_user_id = self.end_user_id

        feedback_deleted = self.feedback_deleted

        kb_documents_deleted = self.kb_documents_deleted

        memories_deleted = self.memories_deleted

        runs_deleted = self.runs_deleted

        thread_erase_dispatched = self.thread_erase_dispatched

        threads_dispatched = self.threads_dispatched

        trace_events_deleted = self.trace_events_deleted

        kb_documents_pending: Union[Unset, list[str]] = UNSET
        if not isinstance(self.kb_documents_pending, Unset):
            kb_documents_pending = self.kb_documents_pending

        kb_partial = self.kb_partial

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "assets_deleted": assets_deleted,
                "conversations_deleted": conversations_deleted,
                "end_user_id": end_user_id,
                "feedback_deleted": feedback_deleted,
                "kb_documents_deleted": kb_documents_deleted,
                "memories_deleted": memories_deleted,
                "runs_deleted": runs_deleted,
                "thread_erase_dispatched": thread_erase_dispatched,
                "threads_dispatched": threads_dispatched,
                "trace_events_deleted": trace_events_deleted,
            }
        )
        if kb_documents_pending is not UNSET:
            field_dict["kb_documents_pending"] = kb_documents_pending
        if kb_partial is not UNSET:
            field_dict["kb_partial"] = kb_partial

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        assets_deleted = d.pop("assets_deleted")

        conversations_deleted = d.pop("conversations_deleted")

        end_user_id = d.pop("end_user_id")

        feedback_deleted = d.pop("feedback_deleted")

        kb_documents_deleted = d.pop("kb_documents_deleted")

        memories_deleted = d.pop("memories_deleted")

        runs_deleted = d.pop("runs_deleted")

        thread_erase_dispatched = d.pop("thread_erase_dispatched")

        threads_dispatched = d.pop("threads_dispatched")

        trace_events_deleted = d.pop("trace_events_deleted")

        kb_documents_pending = cast(list[str], d.pop("kb_documents_pending", UNSET))

        kb_partial = d.pop("kb_partial", UNSET)

        privacy_erase_result = cls(
            assets_deleted=assets_deleted,
            conversations_deleted=conversations_deleted,
            end_user_id=end_user_id,
            feedback_deleted=feedback_deleted,
            kb_documents_deleted=kb_documents_deleted,
            memories_deleted=memories_deleted,
            runs_deleted=runs_deleted,
            thread_erase_dispatched=thread_erase_dispatched,
            threads_dispatched=threads_dispatched,
            trace_events_deleted=trace_events_deleted,
            kb_documents_pending=kb_documents_pending,
            kb_partial=kb_partial,
        )

        privacy_erase_result.additional_properties = d
        return privacy_erase_result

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
