from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.studio_test_run_in_input_type_0 import StudioTestRunInInputType0


T = TypeVar("T", bound="StudioTestRunIn")


@_attrs_define
class StudioTestRunIn:
    """Optional test-run body (P3.4): run from this node instead of the whole
    flow — everything upstream must be covered by pinned outputs. `simulate`
    (P7.4) is the editor "Preview run": the same mode eval case runs use —
    side-effecting tools return mocks and every call is recorded, so a
    preview can never fire a real side effect.

    `input` is the trigger payload, in the same shape `/v1 …/run` takes: one
    JSON object becomes the trigger's single item, so `{{ $json['topic'] }}`
    resolves in the editor exactly as it does on a triggered run. It is run
    state, not flow state — it is staged per run and never enters the draft
    definition (that is what `pinned_data` is for).

        Attributes:
            input_ (Union['StudioTestRunInInputType0', None, Unset]):
            simulate (Union[Unset, bool]):  Default: False.
            start_node_id (Union[None, Unset, str]):
    """

    input_: Union["StudioTestRunInInputType0", None, Unset] = UNSET
    simulate: Union[Unset, bool] = False
    start_node_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.studio_test_run_in_input_type_0 import StudioTestRunInInputType0

        input_: Union[None, Unset, dict[str, Any]]
        if isinstance(self.input_, Unset):
            input_ = UNSET
        elif isinstance(self.input_, StudioTestRunInInputType0):
            input_ = self.input_.to_dict()
        else:
            input_ = self.input_

        simulate = self.simulate

        start_node_id: Union[None, Unset, str]
        if isinstance(self.start_node_id, Unset):
            start_node_id = UNSET
        else:
            start_node_id = self.start_node_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if input_ is not UNSET:
            field_dict["input"] = input_
        if simulate is not UNSET:
            field_dict["simulate"] = simulate
        if start_node_id is not UNSET:
            field_dict["start_node_id"] = start_node_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.studio_test_run_in_input_type_0 import StudioTestRunInInputType0

        d = dict(src_dict)

        def _parse_input_(data: object) -> Union["StudioTestRunInInputType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                input_type_0 = StudioTestRunInInputType0.from_dict(data)

                return input_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StudioTestRunInInputType0", None, Unset], data)

        input_ = _parse_input_(d.pop("input", UNSET))

        simulate = d.pop("simulate", UNSET)

        def _parse_start_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        start_node_id = _parse_start_node_id(d.pop("start_node_id", UNSET))

        studio_test_run_in = cls(
            input_=input_,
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
