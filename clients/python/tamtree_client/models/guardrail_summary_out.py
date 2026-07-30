import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.guardrail_summary_out_fingerprint_type_0 import GuardrailSummaryOutFingerprintType0


T = TypeVar("T", bound="GuardrailSummaryOut")


@_attrs_define
class GuardrailSummaryOut:
    """The Trust page's cached AI summary (D1). All fields are `None` when no
    summary has ever been generated — GET never generates one (that costs a
    model call), so an empty response is a valid, expected state, not an
    error. `fingerprint` is opaque to the client beyond D3's staleness
    comparison; `model_profile` rides alongside it so a reviewer change is a
    plain string comparison rather than a fingerprint decode.

        Attributes:
            created_at (Union[None, Unset, datetime.datetime]):
            days (Union[None, Unset, int]):
            fingerprint (Union['GuardrailSummaryOutFingerprintType0', None, Unset]):
            model_profile (Union[None, Unset, str]):
            summary (Union[None, Unset, str]):
    """

    created_at: Union[None, Unset, datetime.datetime] = UNSET
    days: Union[None, Unset, int] = UNSET
    fingerprint: Union["GuardrailSummaryOutFingerprintType0", None, Unset] = UNSET
    model_profile: Union[None, Unset, str] = UNSET
    summary: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.guardrail_summary_out_fingerprint_type_0 import GuardrailSummaryOutFingerprintType0

        created_at: Union[None, Unset, str]
        if isinstance(self.created_at, Unset):
            created_at = UNSET
        elif isinstance(self.created_at, datetime.datetime):
            created_at = self.created_at.isoformat()
        else:
            created_at = self.created_at

        days: Union[None, Unset, int]
        if isinstance(self.days, Unset):
            days = UNSET
        else:
            days = self.days

        fingerprint: Union[None, Unset, dict[str, Any]]
        if isinstance(self.fingerprint, Unset):
            fingerprint = UNSET
        elif isinstance(self.fingerprint, GuardrailSummaryOutFingerprintType0):
            fingerprint = self.fingerprint.to_dict()
        else:
            fingerprint = self.fingerprint

        model_profile: Union[None, Unset, str]
        if isinstance(self.model_profile, Unset):
            model_profile = UNSET
        else:
            model_profile = self.model_profile

        summary: Union[None, Unset, str]
        if isinstance(self.summary, Unset):
            summary = UNSET
        else:
            summary = self.summary

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if created_at is not UNSET:
            field_dict["created_at"] = created_at
        if days is not UNSET:
            field_dict["days"] = days
        if fingerprint is not UNSET:
            field_dict["fingerprint"] = fingerprint
        if model_profile is not UNSET:
            field_dict["model_profile"] = model_profile
        if summary is not UNSET:
            field_dict["summary"] = summary

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.guardrail_summary_out_fingerprint_type_0 import GuardrailSummaryOutFingerprintType0

        d = dict(src_dict)

        def _parse_created_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                created_at_type_0 = isoparse(data)

                return created_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        created_at = _parse_created_at(d.pop("created_at", UNSET))

        def _parse_days(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        days = _parse_days(d.pop("days", UNSET))

        def _parse_fingerprint(data: object) -> Union["GuardrailSummaryOutFingerprintType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fingerprint_type_0 = GuardrailSummaryOutFingerprintType0.from_dict(data)

                return fingerprint_type_0
            except:  # noqa: E722
                pass
            return cast(Union["GuardrailSummaryOutFingerprintType0", None, Unset], data)

        fingerprint = _parse_fingerprint(d.pop("fingerprint", UNSET))

        def _parse_model_profile(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile = _parse_model_profile(d.pop("model_profile", UNSET))

        def _parse_summary(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        summary = _parse_summary(d.pop("summary", UNSET))

        guardrail_summary_out = cls(
            created_at=created_at,
            days=days,
            fingerprint=fingerprint,
            model_profile=model_profile,
            summary=summary,
        )

        guardrail_summary_out.additional_properties = d
        return guardrail_summary_out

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
