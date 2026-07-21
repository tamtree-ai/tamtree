from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="StudioTestRunIn")


@_attrs_define
class StudioTestRunIn:
    """Optional test-run body (P3.4): run from this node instead of the whole
    flow — everything upstream must be covered by pinned outputs. `simulate`
    (P7.4) is the editor "Preview run": the same mode eval case runs use —
    side-effecting tools return mocks and every call is recorded, so a
    preview can never fire a real side effect.

        Attributes:
            simulate (Union[Unset, bool]):  Default: False.
            start_node_id (Union[None, Unset, str]):
    """

    simulate: Union[Unset, bool] = False
    start_node_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        simulate = self.simulate

        start_node_id: Union[None, Unset, str]
        if isinstance(self.start_node_id, Unset):
            start_node_id = UNSET
        else:
            start_node_id = self.start_node_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if simulate is not UNSET:
            field_dict["simulate"] = simulate
        if start_node_id is not UNSET:
            field_dict["start_node_id"] = start_node_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        simulate = d.pop("simulate", UNSET)

        def _parse_start_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        start_node_id = _parse_start_node_id(d.pop("start_node_id", UNSET))

        studio_test_run_in = cls(
            simulate=simulate,
            start_node_id=start_node_id,
        )

        studio_test_run_in.additional_properties = d
        return studio_test_run_in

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
