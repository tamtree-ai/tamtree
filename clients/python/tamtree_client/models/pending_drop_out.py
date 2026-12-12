import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="PendingDropOut")


@_attrs_define
class PendingDropOut:
    """2.4: a collection a drop failed to remove. Retried every few minutes
    while its connection exists; one whose connection is gone waits for
    someone to remove it by hand and say so.

        Attributes:
            attempts (int):
            connection_id (Union[None, str]):
            connection_name (Union[None, str]):
            created_at (datetime.datetime):
            id (str):
            index_key (str):
            last_attempt_at (datetime.datetime):
            last_error (str):
            reason (str):
            vector_store (str):
    """

    attempts: int
    connection_id: Union[None, str]
    connection_name: Union[None, str]
    created_at: datetime.datetime
    id: str
    index_key: str
    last_attempt_at: datetime.datetime
    last_error: str
    reason: str
    vector_store: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        attempts = self.attempts

        connection_id: Union[None, str]
        connection_id = self.connection_id

        connection_name: Union[None, str]
        connection_name = self.connection_name

        created_at = self.created_at.isoformat()

        id = self.id

        index_key = self.index_key

        last_attempt_at = self.last_attempt_at.isoformat()

        last_error = self.last_error

        reason = self.reason

        vector_store = self.vector_store

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "attempts": attempts,
                "connection_id": connection_id,
                "connection_name": connection_name,
                "created_at": created_at,
                "id": id,
                "index_key": index_key,
                "last_attempt_at": last_attempt_at,
                "last_error": last_error,
                "reason": reason,
                "vector_store": vector_store,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        attempts = d.pop("attempts")

        def _parse_connection_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        connection_id = _parse_connection_id(d.pop("connection_id"))

        def _parse_connection_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        connection_name = _parse_connection_name(d.pop("connection_name"))

        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        index_key = d.pop("index_key")

        last_attempt_at = isoparse(d.pop("last_attempt_at"))

        last_error = d.pop("last_error")

        reason = d.pop("reason")

        vector_store = d.pop("vector_store")

        pending_drop_out = cls(
            attempts=attempts,
            connection_id=connection_id,
            connection_name=connection_name,
            created_at=created_at,
            id=id,
            index_key=index_key,
            last_attempt_at=last_attempt_at,
            last_error=last_error,
            reason=reason,
            vector_store=vector_store,
        )

        pending_drop_out.additional_properties = d
        return pending_drop_out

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
