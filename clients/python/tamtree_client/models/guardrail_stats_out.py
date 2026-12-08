from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.guardrail_bucket_out import GuardrailBucketOut
    from ..models.guardrail_stats_out_by_action import GuardrailStatsOutByAction
    from ..models.guardrail_stats_out_by_detector import GuardrailStatsOutByDetector
    from ..models.guardrail_stats_out_by_detector_errors import GuardrailStatsOutByDetectorErrors


T = TypeVar("T", bound="GuardrailStatsOut")


@_attrs_define
class GuardrailStatsOut:
    """Windowed aggregates over `guardrail_events`.

    There is deliberately no "checks run" denominator: the runner drops a
    clean pass without recording it (`GuardrailRunner.check` — "clean allows
    are not recorded"), so the table holds only decisions worth keeping.
    `by_action["allow"]` is therefore *noted* allows (a verdict that carried
    a detail, or a fail-open detector error), never checks performed.

        Attributes:
            actions_taken (int):
            by_action (GuardrailStatsOutByAction):
            by_detector (GuardrailStatsOutByDetector):
            days (int):
            detector_errors (int):
            by_bucket (Union[Unset, list['GuardrailBucketOut']]):
            by_detector_errors (Union[Unset, GuardrailStatsOutByDetectorErrors]):
    """

    actions_taken: int
    by_action: "GuardrailStatsOutByAction"
    by_detector: "GuardrailStatsOutByDetector"
    days: int
    detector_errors: int
    by_bucket: Union[Unset, list["GuardrailBucketOut"]] = UNSET
    by_detector_errors: Union[Unset, "GuardrailStatsOutByDetectorErrors"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        actions_taken = self.actions_taken

        by_action = self.by_action.to_dict()

        by_detector = self.by_detector.to_dict()

        days = self.days

        detector_errors = self.detector_errors

        by_bucket: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.by_bucket, Unset):
            by_bucket = []
            for by_bucket_item_data in self.by_bucket:
                by_bucket_item = by_bucket_item_data.to_dict()
                by_bucket.append(by_bucket_item)

        by_detector_errors: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.by_detector_errors, Unset):
            by_detector_errors = self.by_detector_errors.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "actions_taken": actions_taken,
                "by_action": by_action,
                "by_detector": by_detector,
                "days": days,
                "detector_errors": detector_errors,
            }
        )
        if by_bucket is not UNSET:
            field_dict["by_bucket"] = by_bucket
        if by_detector_errors is not UNSET:
            field_dict["by_detector_errors"] = by_detector_errors

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.guardrail_bucket_out import GuardrailBucketOut
        from ..models.guardrail_stats_out_by_action import GuardrailStatsOutByAction
        from ..models.guardrail_stats_out_by_detector import GuardrailStatsOutByDetector
        from ..models.guardrail_stats_out_by_detector_errors import GuardrailStatsOutByDetectorErrors

        d = dict(src_dict)
        actions_taken = d.pop("actions_taken")

        by_action = GuardrailStatsOutByAction.from_dict(d.pop("by_action"))

        by_detector = GuardrailStatsOutByDetector.from_dict(d.pop("by_detector"))

        days = d.pop("days")

        detector_errors = d.pop("detector_errors")

        by_bucket = []
        _by_bucket = d.pop("by_bucket", UNSET)
        for by_bucket_item_data in _by_bucket or []:
            by_bucket_item = GuardrailBucketOut.from_dict(by_bucket_item_data)

            by_bucket.append(by_bucket_item)

        _by_detector_errors = d.pop("by_detector_errors", UNSET)
        by_detector_errors: Union[Unset, GuardrailStatsOutByDetectorErrors]
        if isinstance(_by_detector_errors, Unset):
            by_detector_errors = UNSET
        else:
            by_detector_errors = GuardrailStatsOutByDetectorErrors.from_dict(_by_detector_errors)

        guardrail_stats_out = cls(
            actions_taken=actions_taken,
            by_action=by_action,
            by_detector=by_detector,
            days=days,
            detector_errors=detector_errors,
            by_bucket=by_bucket,
            by_detector_errors=by_detector_errors,
        )

        guardrail_stats_out.additional_properties = d
        return guardrail_stats_out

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
