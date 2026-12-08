from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.notice_block_tone import NoticeBlockTone
from ..types import UNSET, Unset

T = TypeVar("T", bound="NoticeBlock")


@_attrs_define
class NoticeBlock:
    """
    Attributes:
        title (str):
        body (Union[Unset, str]):  Default: ''.
        kind (Union[Literal['notice'], Unset]):  Default: 'notice'.
        tone (Union[Unset, NoticeBlockTone]):  Default: NoticeBlockTone.INFO.
    """

    title: str
    body: Union[Unset, str] = ""
    kind: Union[Literal["notice"], Unset] = "notice"
    tone: Union[Unset, NoticeBlockTone] = NoticeBlockTone.INFO

    def to_dict(self) -> dict[str, Any]:
        title = self.title

        body = self.body

        kind = self.kind

        tone: Union[Unset, str] = UNSET
        if not isinstance(self.tone, Unset):
            tone = self.tone.value

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "title": title,
            }
        )
        if body is not UNSET:
            field_dict["body"] = body
        if kind is not UNSET:
            field_dict["kind"] = kind
        if tone is not UNSET:
            field_dict["tone"] = tone

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        title = d.pop("title")

        body = d.pop("body", UNSET)

        kind = cast(Union[Literal["notice"], Unset], d.pop("kind", UNSET))
        if kind != "notice" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'notice', got '{kind}'")

        _tone = d.pop("tone", UNSET)
        tone: Union[Unset, NoticeBlockTone]
        if isinstance(_tone, Unset):
            tone = UNSET
        else:
            tone = NoticeBlockTone(_tone)

        notice_block = cls(
            title=title,
            body=body,
            kind=kind,
            tone=tone,
        )

        return notice_block
