import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="FlowRollupEntry")


@_attrs_define
class FlowRollupEntry:
    """One flow's window figures, for the `/flows` listing's stat strip,
    sparklines and "most run"/"highest spend" sorts (listing conformance).

        Attributes:
            failed_runs (int):
            flow_id (str):
            runs (int):
            runs_by_day (list[int]):
            spend_usd (float):
            last_run_at (Union[None, Unset, datetime.datetime]):
    """

    failed_runs: int
    flow_id: str
    runs: int
    runs_by_day: list[int]
    spend_usd: float
    last_run_at: Union[None, Unset, datetime.datetime] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        failed_runs = self.failed_runs

        flow_id = self.flow_id

        runs = self.runs

        runs_by_day = self.runs_by_day

        spend_usd = self.spend_usd

        last_run_at: Union[None, Unset, str]
        if isinstance(self.last_run_at, Unset):
            last_run_at = UNSET
        elif isinstance(self.last_run_at, datetime.datetime):
            last_run_at = self.last_run_at.isoformat()
        else:
            last_run_at = self.last_run_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "failed_runs": failed_runs,
                "flow_id": flow_id,
                "runs": runs,
                "runs_by_day": runs_by_day,
                "spend_usd": spend_usd,
            }
        )
        if last_run_at is not UNSET:
            field_dict["last_run_at"] = last_run_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        failed_runs = d.pop("failed_runs")

        flow_id = d.pop("flow_id")

        runs = d.pop("runs")

        runs_by_day = cast(list[int], d.pop("runs_by_day"))

        spend_usd = d.pop("spend_usd")

        def _parse_last_run_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_run_at_type_0 = isoparse(data)

                return last_run_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        last_run_at = _parse_last_run_at(d.pop("last_run_at", UNSET))

        flow_rollup_entry = cls(
            failed_runs=failed_runs,
            flow_id=flow_id,
            runs=runs,
            runs_by_day=runs_by_day,
            spend_usd=spend_usd,
            last_run_at=last_run_at,
        )

        flow_rollup_entry.additional_properties = d
        return flow_rollup_entry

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
