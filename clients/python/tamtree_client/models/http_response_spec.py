from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.http_response_spec_format import HttpResponseSpecFormat
from ..types import UNSET, Unset

T = TypeVar("T", bound="HttpResponseSpec")


@_attrs_define
class HttpResponseSpec:
    """How to read the body, and where the records live inside it (§17.3).

    Attributes:
        format_ (Union[Unset, HttpResponseSpecFormat]):  Default: HttpResponseSpecFormat.JSON.
        record_path (Union[None, Unset, str]):
    """

    format_: Union[Unset, HttpResponseSpecFormat] = HttpResponseSpecFormat.JSON
    record_path: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        format_: Union[Unset, str] = UNSET
        if not isinstance(self.format_, Unset):
            format_ = self.format_.value

        record_path: Union[None, Unset, str]
        if isinstance(self.record_path, Unset):
            record_path = UNSET
        else:
            record_path = self.record_path

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if format_ is not UNSET:
            field_dict["format"] = format_
        if record_path is not UNSET:
            field_dict["record_path"] = record_path

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        _format_ = d.pop("format", UNSET)
        format_: Union[Unset, HttpResponseSpecFormat]
        if isinstance(_format_, Unset):
            format_ = UNSET
        else:
            format_ = HttpResponseSpecFormat(_format_)

        def _parse_record_path(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        record_path = _parse_record_path(d.pop("record_path", UNSET))

        http_response_spec = cls(
            format_=format_,
            record_path=record_path,
        )

        return http_response_spec
