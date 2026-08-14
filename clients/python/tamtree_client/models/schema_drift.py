from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.schema_drift_kind import SchemaDriftKind
from ..types import UNSET, Unset

T = TypeVar("T", bound="SchemaDrift")


@_attrs_define
class SchemaDrift:
    """One way the last run disagreed with what the step promised.

    Nothing here fails a run: `input_schema` is descriptive, not enforced (P12.2
    TR10e), and a declaration that has fallen behind reality is a thing to tell
    the author about, not a reason to refuse their data. It is a badge because
    the alternative — the state of the market — is a silently stale schema and a
    mapping that breaks somewhere downstream, hours later.

        Attributes:
            detail (str):
            kind (SchemaDriftKind):
            path (str):
            expected (Union[None, Unset, str]):
            observed (Union[None, Unset, str]):
    """

    detail: str
    kind: SchemaDriftKind
    path: str
    expected: Union[None, Unset, str] = UNSET
    observed: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        detail = self.detail

        kind = self.kind.value

        path = self.path

        expected: Union[None, Unset, str]
        if isinstance(self.expected, Unset):
            expected = UNSET
        else:
            expected = self.expected

        observed: Union[None, Unset, str]
        if isinstance(self.observed, Unset):
            observed = UNSET
        else:
            observed = self.observed

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "detail": detail,
                "kind": kind,
                "path": path,
            }
        )
        if expected is not UNSET:
            field_dict["expected"] = expected
        if observed is not UNSET:
            field_dict["observed"] = observed

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        detail = d.pop("detail")

        kind = SchemaDriftKind(d.pop("kind"))

        path = d.pop("path")

        def _parse_expected(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        expected = _parse_expected(d.pop("expected", UNSET))

        def _parse_observed(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        observed = _parse_observed(d.pop("observed", UNSET))

        schema_drift = cls(
            detail=detail,
            kind=kind,
            path=path,
            expected=expected,
            observed=observed,
        )

        return schema_drift
