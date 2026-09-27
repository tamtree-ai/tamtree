import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="AgentRollupEntry")


@_attrs_define
class AgentRollupEntry:
    """
    Attributes:
        agent_id (str):
        last_run_at (Union[None, datetime.datetime]):
        own_spend_usd (str):
        referenced_by_flows (int):
        runs (int):
        runs_by_day (list[int]):
        spend_usd (str):
        unattributed_runs (int):
    """

    agent_id: str
    last_run_at: Union[None, datetime.datetime]
    own_spend_usd: str
    referenced_by_flows: int
    runs: int
    runs_by_day: list[int]
    spend_usd: str
    unattributed_runs: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agent_id = self.agent_id

        last_run_at: Union[None, str]
        if isinstance(self.last_run_at, datetime.datetime):
            last_run_at = self.last_run_at.isoformat()
        else:
            last_run_at = self.last_run_at

        own_spend_usd = self.own_spend_usd

        referenced_by_flows = self.referenced_by_flows

        runs = self.runs

        runs_by_day = self.runs_by_day

        spend_usd = self.spend_usd

        unattributed_runs = self.unattributed_runs

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agent_id": agent_id,
                "last_run_at": last_run_at,
                "own_spend_usd": own_spend_usd,
                "referenced_by_flows": referenced_by_flows,
                "runs": runs,
                "runs_by_day": runs_by_day,
                "spend_usd": spend_usd,
                "unattributed_runs": unattributed_runs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        agent_id = d.pop("agent_id")

        def _parse_last_run_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_run_at_type_0 = isoparse(data)

                return last_run_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        last_run_at = _parse_last_run_at(d.pop("last_run_at"))

        own_spend_usd = d.pop("own_spend_usd")

        referenced_by_flows = d.pop("referenced_by_flows")

        runs = d.pop("runs")

        runs_by_day = cast(list[int], d.pop("runs_by_day"))

        spend_usd = d.pop("spend_usd")

        unattributed_runs = d.pop("unattributed_runs")

        agent_rollup_entry = cls(
            agent_id=agent_id,
            last_run_at=last_run_at,
            own_spend_usd=own_spend_usd,
            referenced_by_flows=referenced_by_flows,
            runs=runs,
            runs_by_day=runs_by_day,
            spend_usd=spend_usd,
            unattributed_runs=unattributed_runs,
        )

        agent_rollup_entry.additional_properties = d
        return agent_rollup_entry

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
