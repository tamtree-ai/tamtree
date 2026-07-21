from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.publish_status_out_status import PublishStatusOutStatus
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.gate_result_out import GateResultOut


T = TypeVar("T", bound="PublishStatusOut")


@_attrs_define
class PublishStatusOut:
    """Detailed gate status of a flow's latest version (P7.5): drives the
    editor's publish banner while a gate runs and after it passes/blocks.

        Attributes:
            status (PublishStatusOutStatus):
            version (int):
            eval_score (Union[None, Unset, float]):
            gates (Union[Unset, list['GateResultOut']]):
    """

    status: PublishStatusOutStatus
    version: int
    eval_score: Union[None, Unset, float] = UNSET
    gates: Union[Unset, list["GateResultOut"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        status = self.status.value

        version = self.version

        eval_score: Union[None, Unset, float]
        if isinstance(self.eval_score, Unset):
            eval_score = UNSET
        else:
            eval_score = self.eval_score

        gates: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.gates, Unset):
            gates = []
            for gates_item_data in self.gates:
                gates_item = gates_item_data.to_dict()
                gates.append(gates_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "status": status,
                "version": version,
            }
        )
        if eval_score is not UNSET:
            field_dict["eval_score"] = eval_score
        if gates is not UNSET:
            field_dict["gates"] = gates

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.gate_result_out import GateResultOut

        d = dict(src_dict)
        status = PublishStatusOutStatus(d.pop("status"))

        version = d.pop("version")

        def _parse_eval_score(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        eval_score = _parse_eval_score(d.pop("eval_score", UNSET))

        gates = []
        _gates = d.pop("gates", UNSET)
        for gates_item_data in _gates or []:
            gates_item = GateResultOut.from_dict(gates_item_data)

            gates.append(gates_item)

        publish_status_out = cls(
            status=status,
            version=version,
            eval_score=eval_score,
            gates=gates,
        )

        publish_status_out.additional_properties = d
        return publish_status_out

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
