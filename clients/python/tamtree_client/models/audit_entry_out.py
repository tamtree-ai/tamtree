import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.audit_entry_out_metadata import AuditEntryOutMetadata


T = TypeVar("T", bound="AuditEntryOut")


@_attrs_define
class AuditEntryOut:
    """
    Attributes:
        action (str):
        actor_name (Union[None, str]):
        actor_role (Union[None, str]):
        actor_user_id (Union[None, str]):
        created_at (datetime.datetime):
        id (str):
        metadata (AuditEntryOutMetadata):
        outcome (str):
        target_id (Union[None, str]):
        target_type (str):
    """

    action: str
    actor_name: Union[None, str]
    actor_role: Union[None, str]
    actor_user_id: Union[None, str]
    created_at: datetime.datetime
    id: str
    metadata: "AuditEntryOutMetadata"
    outcome: str
    target_id: Union[None, str]
    target_type: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        action = self.action

        actor_name: Union[None, str]
        actor_name = self.actor_name

        actor_role: Union[None, str]
        actor_role = self.actor_role

        actor_user_id: Union[None, str]
        actor_user_id = self.actor_user_id

        created_at = self.created_at.isoformat()

        id = self.id

        metadata = self.metadata.to_dict()

        outcome = self.outcome

        target_id: Union[None, str]
        target_id = self.target_id

        target_type = self.target_type

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "action": action,
                "actor_name": actor_name,
                "actor_role": actor_role,
                "actor_user_id": actor_user_id,
                "created_at": created_at,
                "id": id,
                "metadata": metadata,
                "outcome": outcome,
                "target_id": target_id,
                "target_type": target_type,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.audit_entry_out_metadata import AuditEntryOutMetadata

        d = dict(src_dict)
        action = d.pop("action")

        def _parse_actor_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        actor_name = _parse_actor_name(d.pop("actor_name"))

        def _parse_actor_role(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        actor_role = _parse_actor_role(d.pop("actor_role"))

        def _parse_actor_user_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        actor_user_id = _parse_actor_user_id(d.pop("actor_user_id"))

        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        metadata = AuditEntryOutMetadata.from_dict(d.pop("metadata"))

        outcome = d.pop("outcome")

        def _parse_target_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        target_id = _parse_target_id(d.pop("target_id"))

        target_type = d.pop("target_type")

        audit_entry_out = cls(
            action=action,
            actor_name=actor_name,
            actor_role=actor_role,
            actor_user_id=actor_user_id,
            created_at=created_at,
            id=id,
            metadata=metadata,
            outcome=outcome,
            target_id=target_id,
            target_type=target_type,
        )

        audit_entry_out.additional_properties = d
        return audit_entry_out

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
