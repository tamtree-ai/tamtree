import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="EvalRunDetail")


@_attrs_define
class EvalRunDetail:
    """
    Attributes:
        completed_at (Union[None, datetime.datetime]):
        created_at (datetime.datetime):
        error (Union[None, str]):
        flow_id (str):
        flow_version (int):
        id (str):
        score (Union[None, float]):
        status (str):
        suite_id (str):
        results (Union[Unset, list[Any]]):
    """

    completed_at: Union[None, datetime.datetime]
    created_at: datetime.datetime
    error: Union[None, str]
    flow_id: str
    flow_version: int
    id: str
    score: Union[None, float]
    status: str
    suite_id: str
    results: Union[Unset, list[Any]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        completed_at: Union[None, str]
        if isinstance(self.completed_at, datetime.datetime):
            completed_at = self.completed_at.isoformat()
        else:
            completed_at = self.completed_at

        created_at = self.created_at.isoformat()

        error: Union[None, str]
        error = self.error

        flow_id = self.flow_id

        flow_version = self.flow_version

        id = self.id

        score: Union[None, float]
        score = self.score

        status = self.status

        suite_id = self.suite_id

        results: Union[Unset, list[Any]] = UNSET
        if not isinstance(self.results, Unset):
            results = self.results

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "completed_at": completed_at,
                "created_at": created_at,
                "error": error,
                "flow_id": flow_id,
                "flow_version": flow_version,
                "id": id,
                "score": score,
                "status": status,
                "suite_id": suite_id,
            }
        )
        if results is not UNSET:
            field_dict["results"] = results

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_completed_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                completed_at_type_0 = isoparse(data)

                return completed_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        completed_at = _parse_completed_at(d.pop("completed_at"))

        created_at = isoparse(d.pop("created_at"))

        def _parse_error(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        error = _parse_error(d.pop("error"))

        flow_id = d.pop("flow_id")

        flow_version = d.pop("flow_version")

        id = d.pop("id")

        def _parse_score(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        score = _parse_score(d.pop("score"))

        status = d.pop("status")

        suite_id = d.pop("suite_id")

        results = cast(list[Any], d.pop("results", UNSET))

        eval_run_detail = cls(
            completed_at=completed_at,
            created_at=created_at,
            error=error,
            flow_id=flow_id,
            flow_version=flow_version,
            id=id,
            score=score,
            status=status,
            suite_id=suite_id,
            results=results,
        )

        eval_run_detail.additional_properties = d
        return eval_run_detail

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
