from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.agent_model_usage import AgentModelUsage
    from ..models.agent_used_by_flow import AgentUsedByFlow


T = TypeVar("T", bound="AgentInsights")


@_attrs_define
class AgentInsights:
    """
    Attributes:
        avg_cost_per_run_usd (Union[None, str]):
        avg_run_ms (Union[None, float]):
        avg_tokens_in_per_turn (Union[None, int]):
        avg_tokens_out_per_turn (Union[None, int]):
        cost_estimated (str):
        cost_exact (str):
        models (list['AgentModelUsage']):
        own_cost_usd (str):
        runs (int):
        spend_today_usd (str):
        total_cost_usd (str):
        total_tokens_in (int):
        total_tokens_out (int):
        unattributed_runs (int):
        unpriced_calls (int):
        used_by (list['AgentUsedByFlow']):
        window_days (int):
    """

    avg_cost_per_run_usd: Union[None, str]
    avg_run_ms: Union[None, float]
    avg_tokens_in_per_turn: Union[None, int]
    avg_tokens_out_per_turn: Union[None, int]
    cost_estimated: str
    cost_exact: str
    models: list["AgentModelUsage"]
    own_cost_usd: str
    runs: int
    spend_today_usd: str
    total_cost_usd: str
    total_tokens_in: int
    total_tokens_out: int
    unattributed_runs: int
    unpriced_calls: int
    used_by: list["AgentUsedByFlow"]
    window_days: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        avg_cost_per_run_usd: Union[None, str]
        avg_cost_per_run_usd = self.avg_cost_per_run_usd

        avg_run_ms: Union[None, float]
        avg_run_ms = self.avg_run_ms

        avg_tokens_in_per_turn: Union[None, int]
        avg_tokens_in_per_turn = self.avg_tokens_in_per_turn

        avg_tokens_out_per_turn: Union[None, int]
        avg_tokens_out_per_turn = self.avg_tokens_out_per_turn

        cost_estimated = self.cost_estimated

        cost_exact = self.cost_exact

        models = []
        for models_item_data in self.models:
            models_item = models_item_data.to_dict()
            models.append(models_item)

        own_cost_usd = self.own_cost_usd

        runs = self.runs

        spend_today_usd = self.spend_today_usd

        total_cost_usd = self.total_cost_usd

        total_tokens_in = self.total_tokens_in

        total_tokens_out = self.total_tokens_out

        unattributed_runs = self.unattributed_runs

        unpriced_calls = self.unpriced_calls

        used_by = []
        for used_by_item_data in self.used_by:
            used_by_item = used_by_item_data.to_dict()
            used_by.append(used_by_item)

        window_days = self.window_days

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "avg_cost_per_run_usd": avg_cost_per_run_usd,
                "avg_run_ms": avg_run_ms,
                "avg_tokens_in_per_turn": avg_tokens_in_per_turn,
                "avg_tokens_out_per_turn": avg_tokens_out_per_turn,
                "cost_estimated": cost_estimated,
                "cost_exact": cost_exact,
                "models": models,
                "own_cost_usd": own_cost_usd,
                "runs": runs,
                "spend_today_usd": spend_today_usd,
                "total_cost_usd": total_cost_usd,
                "total_tokens_in": total_tokens_in,
                "total_tokens_out": total_tokens_out,
                "unattributed_runs": unattributed_runs,
                "unpriced_calls": unpriced_calls,
                "used_by": used_by,
                "window_days": window_days,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_model_usage import AgentModelUsage
        from ..models.agent_used_by_flow import AgentUsedByFlow

        d = dict(src_dict)

        def _parse_avg_cost_per_run_usd(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        avg_cost_per_run_usd = _parse_avg_cost_per_run_usd(d.pop("avg_cost_per_run_usd"))

        def _parse_avg_run_ms(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        avg_run_ms = _parse_avg_run_ms(d.pop("avg_run_ms"))

        def _parse_avg_tokens_in_per_turn(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        avg_tokens_in_per_turn = _parse_avg_tokens_in_per_turn(d.pop("avg_tokens_in_per_turn"))

        def _parse_avg_tokens_out_per_turn(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        avg_tokens_out_per_turn = _parse_avg_tokens_out_per_turn(d.pop("avg_tokens_out_per_turn"))

        cost_estimated = d.pop("cost_estimated")

        cost_exact = d.pop("cost_exact")

        models = []
        _models = d.pop("models")
        for models_item_data in _models:
            models_item = AgentModelUsage.from_dict(models_item_data)

            models.append(models_item)

        own_cost_usd = d.pop("own_cost_usd")

        runs = d.pop("runs")

        spend_today_usd = d.pop("spend_today_usd")

        total_cost_usd = d.pop("total_cost_usd")

        total_tokens_in = d.pop("total_tokens_in")

        total_tokens_out = d.pop("total_tokens_out")

        unattributed_runs = d.pop("unattributed_runs")

        unpriced_calls = d.pop("unpriced_calls")

        used_by = []
        _used_by = d.pop("used_by")
        for used_by_item_data in _used_by:
            used_by_item = AgentUsedByFlow.from_dict(used_by_item_data)

            used_by.append(used_by_item)

        window_days = d.pop("window_days")

        agent_insights = cls(
            avg_cost_per_run_usd=avg_cost_per_run_usd,
            avg_run_ms=avg_run_ms,
            avg_tokens_in_per_turn=avg_tokens_in_per_turn,
            avg_tokens_out_per_turn=avg_tokens_out_per_turn,
            cost_estimated=cost_estimated,
            cost_exact=cost_exact,
            models=models,
            own_cost_usd=own_cost_usd,
            runs=runs,
            spend_today_usd=spend_today_usd,
            total_cost_usd=total_cost_usd,
            total_tokens_in=total_tokens_in,
            total_tokens_out=total_tokens_out,
            unattributed_runs=unattributed_runs,
            unpriced_calls=unpriced_calls,
            used_by=used_by,
            window_days=window_days,
        )

        agent_insights.additional_properties = d
        return agent_insights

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
