import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="GuardrailBucketOut")


@_attrs_define
class GuardrailBucketOut:
    """One point on the Trust Centre timeline (TC-D13): a fixed-width slice
    of the window, gap-filled to zero so the chart never has holes.

        Attributes:
            blocked (int):
            errored (int):
            redacted (int):
            start (datetime.datetime):
            stepped_in (int):
            to_human (int):
    """

    blocked: int
    errored: int
    redacted: int
    start: datetime.datetime
    stepped_in: int
    to_human: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        blocked = self.blocked

        errored = self.errored

        redacted = self.redacted

        start = self.start.isoformat()

        stepped_in = self.stepped_in

        to_human = self.to_human

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "blocked": blocked,
                "errored": errored,
                "redacted": redacted,
                "start": start,
                "stepped_in": stepped_in,
                "to_human": to_human,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        blocked = d.pop("blocked")

        errored = d.pop("errored")

        redacted = d.pop("redacted")

        start = isoparse(d.pop("start"))

        stepped_in = d.pop("stepped_in")

        to_human = d.pop("to_human")

        guardrail_bucket_out = cls(
            blocked=blocked,
            errored=errored,
            redacted=redacted,
            start=start,
            stepped_in=stepped_in,
            to_human=to_human,
        )

        guardrail_bucket_out.additional_properties = d
        return guardrail_bucket_out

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
