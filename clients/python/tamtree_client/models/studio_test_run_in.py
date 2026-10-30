from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.studio_test_run_in_scope_type_0 import StudioTestRunInScopeType0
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
            case_id (Union[None, Unset, str]):
            dry_run (Union[Unset, bool]):  Default: False.
            input_ (Union['StudioTestRunInInputType0', None, Unset]):
            live (Union[Unset, list[str]]):
            rerun (Union[Unset, list[str]]):
            scope (Union[None, StudioTestRunInScopeType0, Unset]):
            simulate (Union[Unset, bool]):  Default: False.
            source_run_id (Union[None, Unset, str]):
            start_node_id (Union[None, Unset, str]):
            stop_before (Union[Unset, list[str]]):
    """

    case_id: Union[None, Unset, str] = UNSET
    dry_run: Union[Unset, bool] = False
    input_: Union["StudioTestRunInInputType0", None, Unset] = UNSET
    live: Union[Unset, list[str]] = UNSET
    rerun: Union[Unset, list[str]] = UNSET
    scope: Union[None, StudioTestRunInScopeType0, Unset] = UNSET
    simulate: Union[Unset, bool] = False
    source_run_id: Union[None, Unset, str] = UNSET
    start_node_id: Union[None, Unset, str] = UNSET
    stop_before: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.studio_test_run_in_input_type_0 import StudioTestRunInInputType0

        case_id: Union[None, Unset, str]
        if isinstance(self.case_id, Unset):
            case_id = UNSET
        else:
            case_id = self.case_id

        dry_run = self.dry_run

        input_: Union[None, Unset, dict[str, Any]]
        if isinstance(self.input_, Unset):
            input_ = UNSET
        elif isinstance(self.input_, StudioTestRunInInputType0):
            input_ = self.input_.to_dict()
        else:
            input_ = self.input_

        live: Union[Unset, list[str]] = UNSET
        if not isinstance(self.live, Unset):
            live = self.live

        rerun: Union[Unset, list[str]] = UNSET
        if not isinstance(self.rerun, Unset):
            rerun = self.rerun

        scope: Union[None, Unset, str]
        if isinstance(self.scope, Unset):
            scope = UNSET
        elif isinstance(self.scope, StudioTestRunInScopeType0):
            scope = self.scope.value
        else:
            scope = self.scope

        simulate = self.simulate

        source_run_id: Union[None, Unset, str]
        if isinstance(self.source_run_id, Unset):
            source_run_id = UNSET
        else:
            source_run_id = self.source_run_id

        start_node_id: Union[None, Unset, str]
        if isinstance(self.start_node_id, Unset):
            start_node_id = UNSET
        else:
            start_node_id = self.start_node_id

        stop_before: Union[Unset, list[str]] = UNSET
        if not isinstance(self.stop_before, Unset):
            stop_before = self.stop_before

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if case_id is not UNSET:
            field_dict["case_id"] = case_id
        if dry_run is not UNSET:
            field_dict["dry_run"] = dry_run
        if input_ is not UNSET:
            field_dict["input"] = input_
        if live is not UNSET:
            field_dict["live"] = live
        if rerun is not UNSET:
            field_dict["rerun"] = rerun
        if scope is not UNSET:
            field_dict["scope"] = scope
        if simulate is not UNSET:
            field_dict["simulate"] = simulate
        if source_run_id is not UNSET:
            field_dict["source_run_id"] = source_run_id
        if start_node_id is not UNSET:
            field_dict["start_node_id"] = start_node_id
        if stop_before is not UNSET:
            field_dict["stop_before"] = stop_before

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.studio_test_run_in_input_type_0 import StudioTestRunInInputType0

        d = dict(src_dict)

        def _parse_case_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        case_id = _parse_case_id(d.pop("case_id", UNSET))

        dry_run = d.pop("dry_run", UNSET)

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

        live = cast(list[str], d.pop("live", UNSET))

        rerun = cast(list[str], d.pop("rerun", UNSET))

        def _parse_scope(data: object) -> Union[None, StudioTestRunInScopeType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                scope_type_0 = StudioTestRunInScopeType0(data)

                return scope_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, StudioTestRunInScopeType0, Unset], data)

        scope = _parse_scope(d.pop("scope", UNSET))

        simulate = d.pop("simulate", UNSET)

        def _parse_source_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        source_run_id = _parse_source_run_id(d.pop("source_run_id", UNSET))

        def _parse_start_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        start_node_id = _parse_start_node_id(d.pop("start_node_id", UNSET))

        stop_before = cast(list[str], d.pop("stop_before", UNSET))

        studio_test_run_in = cls(
            case_id=case_id,
            dry_run=dry_run,
            input_=input_,
            live=live,
            rerun=rerun,
            scope=scope,
            simulate=simulate,
            source_run_id=source_run_id,
            start_node_id=start_node_id,
            stop_before=stop_before,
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
