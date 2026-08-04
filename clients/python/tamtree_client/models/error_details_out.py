import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.error_details_out_context import ErrorDetailsOutContext


T = TypeVar("T", bound="ErrorDetailsOut")


@_attrs_define
class ErrorDetailsOut:
    """D-E8 (T3.2b): the operator's capture behind a failed run — the exact
    payload the tenant-facing banner replaced with a sentence and a reference.

    Served **only** where `TAMTREE_SHOW_ERROR_DETAILS` is set, and only then
    because the flag's documented meaning is "whoever can open this page is the
    operator". It is a separate model from `RunError` on purpose: nothing here
    is ever part of the run resource, it is a join the deployment opted into.

        Attributes:
            activity (Union[None, str]):
            attempt (int):
            captured_at (datetime.datetime):
            context (ErrorDetailsOutContext):
            exception_class (str):
            message (str):
            ref (str):
            traceback (str):
    """

    activity: Union[None, str]
    attempt: int
    captured_at: datetime.datetime
    context: "ErrorDetailsOutContext"
    exception_class: str
    message: str
    ref: str
    traceback: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        activity: Union[None, str]
        activity = self.activity

        attempt = self.attempt

        captured_at = self.captured_at.isoformat()

        context = self.context.to_dict()

        exception_class = self.exception_class

        message = self.message

        ref = self.ref

        traceback = self.traceback

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "activity": activity,
                "attempt": attempt,
                "captured_at": captured_at,
                "context": context,
                "exception_class": exception_class,
                "message": message,
                "ref": ref,
                "traceback": traceback,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.error_details_out_context import ErrorDetailsOutContext

        d = dict(src_dict)

        def _parse_activity(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        activity = _parse_activity(d.pop("activity"))

        attempt = d.pop("attempt")

        captured_at = isoparse(d.pop("captured_at"))

        context = ErrorDetailsOutContext.from_dict(d.pop("context"))

        exception_class = d.pop("exception_class")

        message = d.pop("message")

        ref = d.pop("ref")

        traceback = d.pop("traceback")

        error_details_out = cls(
            activity=activity,
            attempt=attempt,
            captured_at=captured_at,
            context=context,
            exception_class=exception_class,
            message=message,
            ref=ref,
            traceback=traceback,
        )

        error_details_out.additional_properties = d
        return error_details_out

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
