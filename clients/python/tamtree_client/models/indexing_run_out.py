import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="IndexingRunOut")


@_attrs_define
class IndexingRunOut:
    """One pipeline run that wrote into this knowledge base (P9.3).

    Attributes:
        chunks (int):
        documents (int):
        finished_at (Union[None, datetime.datetime]):
        flow_id (str):
        flow_name (str):
        run_id (str):
        started_at (Union[None, datetime.datetime]):
        status (str):
    """

    chunks: int
    documents: int
    finished_at: Union[None, datetime.datetime]
    flow_id: str
    flow_name: str
    run_id: str
    started_at: Union[None, datetime.datetime]
    status: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        chunks = self.chunks

        documents = self.documents

        finished_at: Union[None, str]
        if isinstance(self.finished_at, datetime.datetime):
            finished_at = self.finished_at.isoformat()
        else:
            finished_at = self.finished_at

        flow_id = self.flow_id

        flow_name = self.flow_name

        run_id = self.run_id

        started_at: Union[None, str]
        if isinstance(self.started_at, datetime.datetime):
            started_at = self.started_at.isoformat()
        else:
            started_at = self.started_at

        status = self.status

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "chunks": chunks,
                "documents": documents,
                "finished_at": finished_at,
                "flow_id": flow_id,
                "flow_name": flow_name,
                "run_id": run_id,
                "started_at": started_at,
                "status": status,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        chunks = d.pop("chunks")

        documents = d.pop("documents")

        def _parse_finished_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                finished_at_type_0 = isoparse(data)

                return finished_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        finished_at = _parse_finished_at(d.pop("finished_at"))

        flow_id = d.pop("flow_id")

        flow_name = d.pop("flow_name")

        run_id = d.pop("run_id")

        def _parse_started_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                started_at_type_0 = isoparse(data)

                return started_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        started_at = _parse_started_at(d.pop("started_at"))

        status = d.pop("status")

        indexing_run_out = cls(
            chunks=chunks,
            documents=documents,
            finished_at=finished_at,
            flow_id=flow_id,
            flow_name=flow_name,
            run_id=run_id,
            started_at=started_at,
            status=status,
        )

        indexing_run_out.additional_properties = d
        return indexing_run_out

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
