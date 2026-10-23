from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.suite_import_out_issues import SuiteImportOutIssues


T = TypeVar("T", bound="SuiteImportOut")


@_attrs_define
class SuiteImportOut:
    """
    Attributes:
        created (Union[Unset, list[str]]):
        dry_run (Union[Unset, bool]):  Default: False.
        issues (Union[Unset, SuiteImportOutIssues]):
        updated (Union[Unset, list[str]]):
        warnings (Union[Unset, list[str]]):
    """

    created: Union[Unset, list[str]] = UNSET
    dry_run: Union[Unset, bool] = False
    issues: Union[Unset, "SuiteImportOutIssues"] = UNSET
    updated: Union[Unset, list[str]] = UNSET
    warnings: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created: Union[Unset, list[str]] = UNSET
        if not isinstance(self.created, Unset):
            created = self.created

        dry_run = self.dry_run

        issues: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.issues, Unset):
            issues = self.issues.to_dict()

        updated: Union[Unset, list[str]] = UNSET
        if not isinstance(self.updated, Unset):
            updated = self.updated

        warnings: Union[Unset, list[str]] = UNSET
        if not isinstance(self.warnings, Unset):
            warnings = self.warnings

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if created is not UNSET:
            field_dict["created"] = created
        if dry_run is not UNSET:
            field_dict["dry_run"] = dry_run
        if issues is not UNSET:
            field_dict["issues"] = issues
        if updated is not UNSET:
            field_dict["updated"] = updated
        if warnings is not UNSET:
            field_dict["warnings"] = warnings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.suite_import_out_issues import SuiteImportOutIssues

        d = dict(src_dict)
        created = cast(list[str], d.pop("created", UNSET))

        dry_run = d.pop("dry_run", UNSET)

        _issues = d.pop("issues", UNSET)
        issues: Union[Unset, SuiteImportOutIssues]
        if isinstance(_issues, Unset):
            issues = UNSET
        else:
            issues = SuiteImportOutIssues.from_dict(_issues)

        updated = cast(list[str], d.pop("updated", UNSET))

        warnings = cast(list[str], d.pop("warnings", UNSET))

        suite_import_out = cls(
            created=created,
            dry_run=dry_run,
            issues=issues,
            updated=updated,
            warnings=warnings,
        )

        suite_import_out.additional_properties = d
        return suite_import_out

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
