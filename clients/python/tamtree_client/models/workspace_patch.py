from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="WorkspacePatch")


@_attrs_define
class WorkspacePatch:
    """Partial update: only the fields present in the request body change
    (`max_concurrent_runs: null` explicitly clears the cap back to the
    instance default).

        Attributes:
            agents_may_run_code (Union[None, Unset, bool]):
            max_concurrent_runs (Union[None, Unset, int]):
            name (Union[None, Unset, str]):
    """

    agents_may_run_code: Union[None, Unset, bool] = UNSET
    max_concurrent_runs: Union[None, Unset, int] = UNSET
    name: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agents_may_run_code: Union[None, Unset, bool]
        if isinstance(self.agents_may_run_code, Unset):
            agents_may_run_code = UNSET
        else:
            agents_may_run_code = self.agents_may_run_code

        max_concurrent_runs: Union[None, Unset, int]
        if isinstance(self.max_concurrent_runs, Unset):
            max_concurrent_runs = UNSET
        else:
            max_concurrent_runs = self.max_concurrent_runs

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if agents_may_run_code is not UNSET:
            field_dict["agents_may_run_code"] = agents_may_run_code
        if max_concurrent_runs is not UNSET:
            field_dict["max_concurrent_runs"] = max_concurrent_runs
        if name is not UNSET:
            field_dict["name"] = name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_agents_may_run_code(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        agents_may_run_code = _parse_agents_may_run_code(d.pop("agents_may_run_code", UNSET))

        def _parse_max_concurrent_runs(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        max_concurrent_runs = _parse_max_concurrent_runs(d.pop("max_concurrent_runs", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        workspace_patch = cls(
            agents_may_run_code=agents_may_run_code,
            max_concurrent_runs=max_concurrent_runs,
            name=name,
        )

        workspace_patch.additional_properties = d
        return workspace_patch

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
