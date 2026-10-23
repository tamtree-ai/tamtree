import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.draft_revision_detail_out_source import DraftRevisionDetailOutSource
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.draft_revision_detail_out_summary import DraftRevisionDetailOutSummary
    from ..models.flow_definition import FlowDefinition


T = TypeVar("T", bound="DraftRevisionDetailOut")


@_attrs_define
class DraftRevisionDetailOut:
    """A revision plus the full draft it holds (the diff view's data source).

    Attributes:
        created_at (datetime.datetime):
        definition (FlowDefinition):
        id (str):
        source (DraftRevisionDetailOutSource):
        updated_at (datetime.datetime):
        author_id (Union[None, Unset, str]):
        author_name (Union[None, Unset, str]):
        restored_from (Union[None, Unset, str]):
        summary (Union[Unset, DraftRevisionDetailOutSummary]):
    """

    created_at: datetime.datetime
    definition: "FlowDefinition"
    id: str
    source: DraftRevisionDetailOutSource
    updated_at: datetime.datetime
    author_id: Union[None, Unset, str] = UNSET
    author_name: Union[None, Unset, str] = UNSET
    restored_from: Union[None, Unset, str] = UNSET
    summary: Union[Unset, "DraftRevisionDetailOutSummary"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        definition = self.definition.to_dict()

        id = self.id

        source = self.source.value

        updated_at = self.updated_at.isoformat()

        author_id: Union[None, Unset, str]
        if isinstance(self.author_id, Unset):
            author_id = UNSET
        else:
            author_id = self.author_id

        author_name: Union[None, Unset, str]
        if isinstance(self.author_name, Unset):
            author_name = UNSET
        else:
            author_name = self.author_name

        restored_from: Union[None, Unset, str]
        if isinstance(self.restored_from, Unset):
            restored_from = UNSET
        else:
            restored_from = self.restored_from

        summary: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.summary, Unset):
            summary = self.summary.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "definition": definition,
                "id": id,
                "source": source,
                "updated_at": updated_at,
            }
        )
        if author_id is not UNSET:
            field_dict["author_id"] = author_id
        if author_name is not UNSET:
            field_dict["author_name"] = author_name
        if restored_from is not UNSET:
            field_dict["restored_from"] = restored_from
        if summary is not UNSET:
            field_dict["summary"] = summary

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.draft_revision_detail_out_summary import DraftRevisionDetailOutSummary
        from ..models.flow_definition import FlowDefinition

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        definition = FlowDefinition.from_dict(d.pop("definition"))

        id = d.pop("id")

        source = DraftRevisionDetailOutSource(d.pop("source"))

        updated_at = isoparse(d.pop("updated_at"))

        def _parse_author_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        author_id = _parse_author_id(d.pop("author_id", UNSET))

        def _parse_author_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        author_name = _parse_author_name(d.pop("author_name", UNSET))

        def _parse_restored_from(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        restored_from = _parse_restored_from(d.pop("restored_from", UNSET))

        _summary = d.pop("summary", UNSET)
        summary: Union[Unset, DraftRevisionDetailOutSummary]
        if isinstance(_summary, Unset):
            summary = UNSET
        else:
            summary = DraftRevisionDetailOutSummary.from_dict(_summary)

        draft_revision_detail_out = cls(
            created_at=created_at,
            definition=definition,
            id=id,
            source=source,
            updated_at=updated_at,
            author_id=author_id,
            author_name=author_name,
            restored_from=restored_from,
            summary=summary,
        )

        draft_revision_detail_out.additional_properties = d
        return draft_revision_detail_out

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
