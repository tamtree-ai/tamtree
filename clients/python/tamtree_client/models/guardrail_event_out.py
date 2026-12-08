import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="GuardrailEventOut")


@_attrs_define
class GuardrailEventOut:
    """
    Attributes:
        action (str):
        confidence (float):
        created_at (datetime.datetime):
        detector (str):
        detector_error (bool):
        direction (str):
        id (str):
        tier (str):
        detail (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        flow_version (Union[None, Unset, int]):
        run_id (Union[None, Unset, str]):
        step_id (Union[None, Unset, str]):
    """

    action: str
    confidence: float
    created_at: datetime.datetime
    detector: str
    detector_error: bool
    direction: str
    id: str
    tier: str
    detail: Union[None, Unset, str] = UNSET
    flow_id: Union[None, Unset, str] = UNSET
    flow_version: Union[None, Unset, int] = UNSET
    run_id: Union[None, Unset, str] = UNSET
    step_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        action = self.action

        confidence = self.confidence

        created_at = self.created_at.isoformat()

        detector = self.detector

        detector_error = self.detector_error

        direction = self.direction

        id = self.id

        tier = self.tier

        detail: Union[None, Unset, str]
        if isinstance(self.detail, Unset):
            detail = UNSET
        else:
            detail = self.detail

        flow_id: Union[None, Unset, str]
        if isinstance(self.flow_id, Unset):
            flow_id = UNSET
        else:
            flow_id = self.flow_id

        flow_version: Union[None, Unset, int]
        if isinstance(self.flow_version, Unset):
            flow_version = UNSET
        else:
            flow_version = self.flow_version

        run_id: Union[None, Unset, str]
        if isinstance(self.run_id, Unset):
            run_id = UNSET
        else:
            run_id = self.run_id

        step_id: Union[None, Unset, str]
        if isinstance(self.step_id, Unset):
            step_id = UNSET
        else:
            step_id = self.step_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "action": action,
                "confidence": confidence,
                "created_at": created_at,
                "detector": detector,
                "detector_error": detector_error,
                "direction": direction,
                "id": id,
                "tier": tier,
            }
        )
        if detail is not UNSET:
            field_dict["detail"] = detail
        if flow_id is not UNSET:
            field_dict["flow_id"] = flow_id
        if flow_version is not UNSET:
            field_dict["flow_version"] = flow_version
        if run_id is not UNSET:
            field_dict["run_id"] = run_id
        if step_id is not UNSET:
            field_dict["step_id"] = step_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        action = d.pop("action")

        confidence = d.pop("confidence")

        created_at = isoparse(d.pop("created_at"))

        detector = d.pop("detector")

        detector_error = d.pop("detector_error")

        direction = d.pop("direction")

        id = d.pop("id")

        tier = d.pop("tier")

        def _parse_detail(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        detail = _parse_detail(d.pop("detail", UNSET))

        def _parse_flow_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        flow_id = _parse_flow_id(d.pop("flow_id", UNSET))

        def _parse_flow_version(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        flow_version = _parse_flow_version(d.pop("flow_version", UNSET))

        def _parse_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        run_id = _parse_run_id(d.pop("run_id", UNSET))

        def _parse_step_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        step_id = _parse_step_id(d.pop("step_id", UNSET))

        guardrail_event_out = cls(
            action=action,
            confidence=confidence,
            created_at=created_at,
            detector=detector,
            detector_error=detector_error,
            direction=direction,
            id=id,
            tier=tier,
            detail=detail,
            flow_id=flow_id,
            flow_version=flow_version,
            run_id=run_id,
            step_id=step_id,
        )

        guardrail_event_out.additional_properties = d
        return guardrail_event_out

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
