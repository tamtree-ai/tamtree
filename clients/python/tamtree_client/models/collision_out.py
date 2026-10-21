from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_delta_out import AgentDeltaOut


T = TypeVar("T", bound="CollisionOut")


@_attrs_define
class CollisionOut:
    """One package resource whose name is already taken here (`07 §2.4`).

    Attributes:
        existing_id (str):
        existing_name (str):
        kind (str):
        match (str):
        package_name (str):
        reuse (str):
        suggested_name (str):
        delta (Union['AgentDeltaOut', None, Unset]):
        reuse_blocked_reason (Union[None, Unset, str]):
        update (Union[Unset, bool]):  Default: False.
    """

    existing_id: str
    existing_name: str
    kind: str
    match: str
    package_name: str
    reuse: str
    suggested_name: str
    delta: Union["AgentDeltaOut", None, Unset] = UNSET
    reuse_blocked_reason: Union[None, Unset, str] = UNSET
    update: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.agent_delta_out import AgentDeltaOut

        existing_id = self.existing_id

        existing_name = self.existing_name

        kind = self.kind

        match = self.match

        package_name = self.package_name

        reuse = self.reuse

        suggested_name = self.suggested_name

        delta: Union[None, Unset, dict[str, Any]]
        if isinstance(self.delta, Unset):
            delta = UNSET
        elif isinstance(self.delta, AgentDeltaOut):
            delta = self.delta.to_dict()
        else:
            delta = self.delta

        reuse_blocked_reason: Union[None, Unset, str]
        if isinstance(self.reuse_blocked_reason, Unset):
            reuse_blocked_reason = UNSET
        else:
            reuse_blocked_reason = self.reuse_blocked_reason

        update = self.update

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "existing_id": existing_id,
                "existing_name": existing_name,
                "kind": kind,
                "match": match,
                "package_name": package_name,
                "reuse": reuse,
                "suggested_name": suggested_name,
            }
        )
        if delta is not UNSET:
            field_dict["delta"] = delta
        if reuse_blocked_reason is not UNSET:
            field_dict["reuse_blocked_reason"] = reuse_blocked_reason
        if update is not UNSET:
            field_dict["update"] = update

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_delta_out import AgentDeltaOut

        d = dict(src_dict)
        existing_id = d.pop("existing_id")

        existing_name = d.pop("existing_name")

        kind = d.pop("kind")

        match = d.pop("match")

        package_name = d.pop("package_name")

        reuse = d.pop("reuse")

        suggested_name = d.pop("suggested_name")

        def _parse_delta(data: object) -> Union["AgentDeltaOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                delta_type_0 = AgentDeltaOut.from_dict(data)

                return delta_type_0
            except:  # noqa: E722
                pass
            return cast(Union["AgentDeltaOut", None, Unset], data)

        delta = _parse_delta(d.pop("delta", UNSET))

        def _parse_reuse_blocked_reason(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        reuse_blocked_reason = _parse_reuse_blocked_reason(d.pop("reuse_blocked_reason", UNSET))

        update = d.pop("update", UNSET)

        collision_out = cls(
            existing_id=existing_id,
            existing_name=existing_name,
            kind=kind,
            match=match,
            package_name=package_name,
            reuse=reuse,
            suggested_name=suggested_name,
            delta=delta,
            reuse_blocked_reason=reuse_blocked_reason,
            update=update,
        )

        collision_out.additional_properties = d
        return collision_out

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
