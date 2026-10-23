from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.seed_from_run_keep_config_type_0 import SeedFromRunKeepConfigType0
from ..models.seed_from_run_mock_type_0 import SeedFromRunMockType0
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.seed_from_run_keep_config_type_1 import SeedFromRunKeepConfigType1
    from ..models.seed_from_run_scope_type_0 import SeedFromRunScopeType0


T = TypeVar("T", bound="SeedFromRun")


@_attrs_define
class SeedFromRun:
    """
    Attributes:
        assertions (Union[None, Unset, list[Any]]):
        case_id (Union[None, Unset, str]):
        keep_config (Union['SeedFromRunKeepConfigType1', SeedFromRunKeepConfigType0, Unset]):  Default:
            SeedFromRunKeepConfigType0.ALL.
        mock (Union[SeedFromRunMockType0, Unset, list[str]]):  Default: SeedFromRunMockType0.SIDE_EFFECTING.
        name (Union[Unset, str]):  Default: ''.
        node_id (Union[None, Unset, str]):
        scope (Union['SeedFromRunScopeType0', None, Unset]):
        suggest_checks (Union[Unset, bool]):  Default: False.
    """

    assertions: Union[None, Unset, list[Any]] = UNSET
    case_id: Union[None, Unset, str] = UNSET
    keep_config: Union["SeedFromRunKeepConfigType1", SeedFromRunKeepConfigType0, Unset] = SeedFromRunKeepConfigType0.ALL
    mock: Union[SeedFromRunMockType0, Unset, list[str]] = SeedFromRunMockType0.SIDE_EFFECTING
    name: Union[Unset, str] = ""
    node_id: Union[None, Unset, str] = UNSET
    scope: Union["SeedFromRunScopeType0", None, Unset] = UNSET
    suggest_checks: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.seed_from_run_scope_type_0 import SeedFromRunScopeType0

        assertions: Union[None, Unset, list[Any]]
        if isinstance(self.assertions, Unset):
            assertions = UNSET
        elif isinstance(self.assertions, list):
            assertions = self.assertions

        else:
            assertions = self.assertions

        case_id: Union[None, Unset, str]
        if isinstance(self.case_id, Unset):
            case_id = UNSET
        else:
            case_id = self.case_id

        keep_config: Union[Unset, dict[str, Any], str]
        if isinstance(self.keep_config, Unset):
            keep_config = UNSET
        elif isinstance(self.keep_config, SeedFromRunKeepConfigType0):
            keep_config = self.keep_config.value
        else:
            keep_config = self.keep_config.to_dict()

        mock: Union[Unset, list[str], str]
        if isinstance(self.mock, Unset):
            mock = UNSET
        elif isinstance(self.mock, SeedFromRunMockType0):
            mock = self.mock.value
        else:
            mock = self.mock

        name = self.name

        node_id: Union[None, Unset, str]
        if isinstance(self.node_id, Unset):
            node_id = UNSET
        else:
            node_id = self.node_id

        scope: Union[None, Unset, dict[str, Any]]
        if isinstance(self.scope, Unset):
            scope = UNSET
        elif isinstance(self.scope, SeedFromRunScopeType0):
            scope = self.scope.to_dict()
        else:
            scope = self.scope

        suggest_checks = self.suggest_checks

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if assertions is not UNSET:
            field_dict["assertions"] = assertions
        if case_id is not UNSET:
            field_dict["case_id"] = case_id
        if keep_config is not UNSET:
            field_dict["keep_config"] = keep_config
        if mock is not UNSET:
            field_dict["mock"] = mock
        if name is not UNSET:
            field_dict["name"] = name
        if node_id is not UNSET:
            field_dict["node_id"] = node_id
        if scope is not UNSET:
            field_dict["scope"] = scope
        if suggest_checks is not UNSET:
            field_dict["suggest_checks"] = suggest_checks

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.seed_from_run_keep_config_type_1 import SeedFromRunKeepConfigType1
        from ..models.seed_from_run_scope_type_0 import SeedFromRunScopeType0

        d = dict(src_dict)

        def _parse_assertions(data: object) -> Union[None, Unset, list[Any]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                assertions_type_0 = cast(list[Any], data)

                return assertions_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[Any]], data)

        assertions = _parse_assertions(d.pop("assertions", UNSET))

        def _parse_case_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        case_id = _parse_case_id(d.pop("case_id", UNSET))

        def _parse_keep_config(data: object) -> Union["SeedFromRunKeepConfigType1", SeedFromRunKeepConfigType0, Unset]:
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                keep_config_type_0 = SeedFromRunKeepConfigType0(data)

                return keep_config_type_0
            except:  # noqa: E722
                pass
            if not isinstance(data, dict):
                raise TypeError()
            keep_config_type_1 = SeedFromRunKeepConfigType1.from_dict(data)

            return keep_config_type_1

        keep_config = _parse_keep_config(d.pop("keep_config", UNSET))

        def _parse_mock(data: object) -> Union[SeedFromRunMockType0, Unset, list[str]]:
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                mock_type_0 = SeedFromRunMockType0(data)

                return mock_type_0
            except:  # noqa: E722
                pass
            if not isinstance(data, list):
                raise TypeError()
            mock_type_1 = cast(list[str], data)

            return mock_type_1

        mock = _parse_mock(d.pop("mock", UNSET))

        name = d.pop("name", UNSET)

        def _parse_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        node_id = _parse_node_id(d.pop("node_id", UNSET))

        def _parse_scope(data: object) -> Union["SeedFromRunScopeType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                scope_type_0 = SeedFromRunScopeType0.from_dict(data)

                return scope_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SeedFromRunScopeType0", None, Unset], data)

        scope = _parse_scope(d.pop("scope", UNSET))

        suggest_checks = d.pop("suggest_checks", UNSET)

        seed_from_run = cls(
            assertions=assertions,
            case_id=case_id,
            keep_config=keep_config,
            mock=mock,
            name=name,
            node_id=node_id,
            scope=scope,
            suggest_checks=suggest_checks,
        )

        seed_from_run.additional_properties = d
        return seed_from_run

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
