from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.test_data_source_kind import TestDataSourceKind
from ..types import UNSET, Unset

T = TypeVar("T", bound="TestDataSource")


@_attrs_define
class TestDataSource:
    """Where a trigger's test fixture came from, so the editor can say so.

    The fixture itself is `pinned_data[triggerId]` — items and nothing else, by
    the §17.1 item contract. Provenance is *about* the fixture rather than part
    of it, so it is recorded beside it here rather than by widening the item
    shape, which the engine, the API and every pinned step would then carry.

    Draft-only, exactly like the fixture: both are emptied at publish and at
    git-sync, and the two must be emptied together or a published definition
    would claim a source for a fixture that is no longer there.

        Attributes:
            kind (TestDataSourceKind):
            at (Union[None, Unset, str]):
            run_id (Union[None, Unset, str]):
    """

    kind: TestDataSourceKind
    at: Union[None, Unset, str] = UNSET
    run_id: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        at: Union[None, Unset, str]
        if isinstance(self.at, Unset):
            at = UNSET
        else:
            at = self.at

        run_id: Union[None, Unset, str]
        if isinstance(self.run_id, Unset):
            run_id = UNSET
        else:
            run_id = self.run_id

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "kind": kind,
            }
        )
        if at is not UNSET:
            field_dict["at"] = at
        if run_id is not UNSET:
            field_dict["run_id"] = run_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        kind = TestDataSourceKind(d.pop("kind"))

        def _parse_at(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        at = _parse_at(d.pop("at", UNSET))

        def _parse_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        run_id = _parse_run_id(d.pop("run_id", UNSET))

        test_data_source = cls(
            kind=kind,
            at=at,
            run_id=run_id,
        )

        return test_data_source
