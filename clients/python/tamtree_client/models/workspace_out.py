import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="WorkspaceOut")


@_attrs_define
class WorkspaceOut:
    """
    Attributes:
        created_at (datetime.datetime):
        id (str):
        name (str):
        slug (str):
        agents_may_run_code (Union[Unset, bool]):  Default: False.
        max_concurrent_runs (Union[None, Unset, int]):
    """

    created_at: datetime.datetime
    id: str
    name: str
    slug: str
    agents_may_run_code: Union[Unset, bool] = False
    max_concurrent_runs: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        id = self.id

        name = self.name

        slug = self.slug

        agents_may_run_code = self.agents_may_run_code

        max_concurrent_runs: Union[None, Unset, int]
        if isinstance(self.max_concurrent_runs, Unset):
            max_concurrent_runs = UNSET
        else:
            max_concurrent_runs = self.max_concurrent_runs

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "id": id,
                "name": name,
                "slug": slug,
            }
        )
        if agents_may_run_code is not UNSET:
            field_dict["agents_may_run_code"] = agents_may_run_code
        if max_concurrent_runs is not UNSET:
            field_dict["max_concurrent_runs"] = max_concurrent_runs

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        name = d.pop("name")

        slug = d.pop("slug")

        agents_may_run_code = d.pop("agents_may_run_code", UNSET)

        def _parse_max_concurrent_runs(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        max_concurrent_runs = _parse_max_concurrent_runs(d.pop("max_concurrent_runs", UNSET))

        workspace_out = cls(
            created_at=created_at,
            id=id,
            name=name,
            slug=slug,
            agents_may_run_code=agents_may_run_code,
            max_concurrent_runs=max_concurrent_runs,
        )

        workspace_out.additional_properties = d
        return workspace_out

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
