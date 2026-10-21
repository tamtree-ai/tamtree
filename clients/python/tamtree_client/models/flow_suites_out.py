from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.flow_suite_out import FlowSuiteOut


T = TypeVar("T", bound="FlowSuitesOut")


@_attrs_define
class FlowSuitesOut:
    """
    Attributes:
        gates (Union[Unset, list['FlowSuiteOut']]):
        own (Union['FlowSuiteOut', None, Unset]):
    """

    gates: Union[Unset, list["FlowSuiteOut"]] = UNSET
    own: Union["FlowSuiteOut", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.flow_suite_out import FlowSuiteOut

        gates: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.gates, Unset):
            gates = []
            for gates_item_data in self.gates:
                gates_item = gates_item_data.to_dict()
                gates.append(gates_item)

        own: Union[None, Unset, dict[str, Any]]
        if isinstance(self.own, Unset):
            own = UNSET
        elif isinstance(self.own, FlowSuiteOut):
            own = self.own.to_dict()
        else:
            own = self.own

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if gates is not UNSET:
            field_dict["gates"] = gates
        if own is not UNSET:
            field_dict["own"] = own

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_suite_out import FlowSuiteOut

        d = dict(src_dict)
        gates = []
        _gates = d.pop("gates", UNSET)
        for gates_item_data in _gates or []:
            gates_item = FlowSuiteOut.from_dict(gates_item_data)

            gates.append(gates_item)

        def _parse_own(data: object) -> Union["FlowSuiteOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                own_type_0 = FlowSuiteOut.from_dict(data)

                return own_type_0
            except:  # noqa: E722
                pass
            return cast(Union["FlowSuiteOut", None, Unset], data)

        own = _parse_own(d.pop("own", UNSET))

        flow_suites_out = cls(
            gates=gates,
            own=own,
        )

        flow_suites_out.additional_properties = d
        return flow_suites_out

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
