from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.transcript_turn import TranscriptTurn


T = TypeVar("T", bound="SkillRefineIn")


@_attrs_define
class SkillRefineIn:
    """
    Attributes:
        current_markdown (str):
        instruction (str):
        transcript (Union[Unset, list['TranscriptTurn']]):
    """

    current_markdown: str
    instruction: str
    transcript: Union[Unset, list["TranscriptTurn"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        current_markdown = self.current_markdown

        instruction = self.instruction

        transcript: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.transcript, Unset):
            transcript = []
            for transcript_item_data in self.transcript:
                transcript_item = transcript_item_data.to_dict()
                transcript.append(transcript_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "current_markdown": current_markdown,
                "instruction": instruction,
            }
        )
        if transcript is not UNSET:
            field_dict["transcript"] = transcript

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.transcript_turn import TranscriptTurn

        d = dict(src_dict)
        current_markdown = d.pop("current_markdown")

        instruction = d.pop("instruction")

        transcript = []
        _transcript = d.pop("transcript", UNSET)
        for transcript_item_data in _transcript or []:
            transcript_item = TranscriptTurn.from_dict(transcript_item_data)

            transcript.append(transcript_item)

        skill_refine_in = cls(
            current_markdown=current_markdown,
            instruction=instruction,
            transcript=transcript,
        )

        skill_refine_in.additional_properties = d
        return skill_refine_in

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
