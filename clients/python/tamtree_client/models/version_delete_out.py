import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.version_refusal_out import VersionRefusalOut


T = TypeVar("T", bound="VersionDeleteOut")


@_attrs_define
class VersionDeleteOut:
    """
    Attributes:
        deleted (list[int]):
        refused (list['VersionRefusalOut']):
        runs (int):
        eval_runs (Union[Unset, int]):  Default: 0.
        first_run_at (Union[None, Unset, datetime.datetime]):
        last_run_at (Union[None, Unset, datetime.datetime]):
        preview (Union[Unset, bool]):  Default: False.
    """

    deleted: list[int]
    refused: list["VersionRefusalOut"]
    runs: int
    eval_runs: Union[Unset, int] = 0
    first_run_at: Union[None, Unset, datetime.datetime] = UNSET
    last_run_at: Union[None, Unset, datetime.datetime] = UNSET
    preview: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        deleted = self.deleted

        refused = []
        for refused_item_data in self.refused:
            refused_item = refused_item_data.to_dict()
            refused.append(refused_item)

        runs = self.runs

        eval_runs = self.eval_runs

        first_run_at: Union[None, Unset, str]
        if isinstance(self.first_run_at, Unset):
            first_run_at = UNSET
        elif isinstance(self.first_run_at, datetime.datetime):
            first_run_at = self.first_run_at.isoformat()
        else:
            first_run_at = self.first_run_at

        last_run_at: Union[None, Unset, str]
        if isinstance(self.last_run_at, Unset):
            last_run_at = UNSET
        elif isinstance(self.last_run_at, datetime.datetime):
            last_run_at = self.last_run_at.isoformat()
        else:
            last_run_at = self.last_run_at

        preview = self.preview

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "deleted": deleted,
                "refused": refused,
                "runs": runs,
            }
        )
        if eval_runs is not UNSET:
            field_dict["eval_runs"] = eval_runs
        if first_run_at is not UNSET:
            field_dict["first_run_at"] = first_run_at
        if last_run_at is not UNSET:
            field_dict["last_run_at"] = last_run_at
        if preview is not UNSET:
            field_dict["preview"] = preview

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.version_refusal_out import VersionRefusalOut

        d = dict(src_dict)
        deleted = cast(list[int], d.pop("deleted"))

        refused = []
        _refused = d.pop("refused")
        for refused_item_data in _refused:
            refused_item = VersionRefusalOut.from_dict(refused_item_data)

            refused.append(refused_item)

        runs = d.pop("runs")

        eval_runs = d.pop("eval_runs", UNSET)

        def _parse_first_run_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                first_run_at_type_0 = isoparse(data)

                return first_run_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        first_run_at = _parse_first_run_at(d.pop("first_run_at", UNSET))

        def _parse_last_run_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_run_at_type_0 = isoparse(data)

                return last_run_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        last_run_at = _parse_last_run_at(d.pop("last_run_at", UNSET))

        preview = d.pop("preview", UNSET)

        version_delete_out = cls(
            deleted=deleted,
            refused=refused,
            runs=runs,
            eval_runs=eval_runs,
            first_run_at=first_run_at,
            last_run_at=last_run_at,
            preview=preview,
        )

        version_delete_out.additional_properties = d
        return version_delete_out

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
