from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ChecklistItemOut")


@_attrs_define
class ChecklistItemOut:
    """One line of the post-import checklist (W5.3): what is still left to do
    before the imported workflow works here. `done` items are reassurance —
    the thing the user would otherwise go and check.

        Attributes:
            kind (str):
            title (str):
            detail (Union[Unset, str]):  Default: ''.
            done (Union[Unset, bool]):  Default: False.
            flow_id (Union[None, Unset, str]):
    """

    kind: str
    title: str
    detail: Union[Unset, str] = ""
    done: Union[Unset, bool] = False
    flow_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind

        title = self.title

        detail = self.detail

        done = self.done

        flow_id: Union[None, Unset, str]
        if isinstance(self.flow_id, Unset):
            flow_id = UNSET
        else:
            flow_id = self.flow_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
                "title": title,
            }
        )
        if detail is not UNSET:
            field_dict["detail"] = detail
        if done is not UNSET:
            field_dict["done"] = done
        if flow_id is not UNSET:
            field_dict["flow_id"] = flow_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        kind = d.pop("kind")

        title = d.pop("title")

        detail = d.pop("detail", UNSET)

        done = d.pop("done", UNSET)

        def _parse_flow_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        flow_id = _parse_flow_id(d.pop("flow_id", UNSET))

        checklist_item_out = cls(
            kind=kind,
            title=title,
            detail=detail,
            done=done,
            flow_id=flow_id,
        )

        checklist_item_out.additional_properties = d
        return checklist_item_out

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
