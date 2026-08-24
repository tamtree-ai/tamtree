import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.app_runtime_out_isolation import AppRuntimeOutIsolation


T = TypeVar("T", bound="AppRuntimeOut")


@_attrs_define
class AppRuntimeOut:
    """What this workspace's compute looks like, in the order an admin asks it.

    `tier` is the answer to the SEC-D3 question and takes three values, not two:
    `app_runtime` (the pod runs this workspace's code), `subprocess` (the
    self-host sandbox does), and `unavailable` — a hosted workspace with no
    usable runtime, where the honest answer is that nothing may run code here.
    Reporting that third state as `subprocess` would be the exact lie the
    no-fallback rule exists to prevent.

        Attributes:
            available (bool):
            entitled (bool):
            tier (str):
            agent_version (Union[None, Unset, str]):
            contract_version (Union[None, Unset, int]):
            cpu_millis (Union[None, Unset, int]):
            created_at (Union[None, Unset, datetime.datetime]):
            egress_allowlist (Union[Unset, list[str]]):
            egress_note (Union[None, Unset, str]):
            egress_port (Union[None, Unset, int]):
            endpoint_host (Union[None, Unset, str]):
            idle_gc_seconds (Union[None, Unset, int]):
            image_digest (Union[None, Unset, str]):
            isolation (Union[Unset, AppRuntimeOutIsolation]):
            last_health_at (Union[None, Unset, datetime.datetime]):
            max_timeout_s (Union[None, Unset, int]):
            memory_mb (Union[None, Unset, int]):
            reason (Union[None, Unset, str]):
            release_channel (Union[None, Unset, str]):
            status (Union[None, Unset, str]):
            status_reason (Union[None, Unset, str]):
            updated_at (Union[None, Unset, datetime.datetime]):
    """

    available: bool
    entitled: bool
    tier: str
    agent_version: Union[None, Unset, str] = UNSET
    contract_version: Union[None, Unset, int] = UNSET
    cpu_millis: Union[None, Unset, int] = UNSET
    created_at: Union[None, Unset, datetime.datetime] = UNSET
    egress_allowlist: Union[Unset, list[str]] = UNSET
    egress_note: Union[None, Unset, str] = UNSET
    egress_port: Union[None, Unset, int] = UNSET
    endpoint_host: Union[None, Unset, str] = UNSET
    idle_gc_seconds: Union[None, Unset, int] = UNSET
    image_digest: Union[None, Unset, str] = UNSET
    isolation: Union[Unset, "AppRuntimeOutIsolation"] = UNSET
    last_health_at: Union[None, Unset, datetime.datetime] = UNSET
    max_timeout_s: Union[None, Unset, int] = UNSET
    memory_mb: Union[None, Unset, int] = UNSET
    reason: Union[None, Unset, str] = UNSET
    release_channel: Union[None, Unset, str] = UNSET
    status: Union[None, Unset, str] = UNSET
    status_reason: Union[None, Unset, str] = UNSET
    updated_at: Union[None, Unset, datetime.datetime] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        available = self.available

        entitled = self.entitled

        tier = self.tier

        agent_version: Union[None, Unset, str]
        if isinstance(self.agent_version, Unset):
            agent_version = UNSET
        else:
            agent_version = self.agent_version

        contract_version: Union[None, Unset, int]
        if isinstance(self.contract_version, Unset):
            contract_version = UNSET
        else:
            contract_version = self.contract_version

        cpu_millis: Union[None, Unset, int]
        if isinstance(self.cpu_millis, Unset):
            cpu_millis = UNSET
        else:
            cpu_millis = self.cpu_millis

        created_at: Union[None, Unset, str]
        if isinstance(self.created_at, Unset):
            created_at = UNSET
        elif isinstance(self.created_at, datetime.datetime):
            created_at = self.created_at.isoformat()
        else:
            created_at = self.created_at

        egress_allowlist: Union[Unset, list[str]] = UNSET
        if not isinstance(self.egress_allowlist, Unset):
            egress_allowlist = self.egress_allowlist

        egress_note: Union[None, Unset, str]
        if isinstance(self.egress_note, Unset):
            egress_note = UNSET
        else:
            egress_note = self.egress_note

        egress_port: Union[None, Unset, int]
        if isinstance(self.egress_port, Unset):
            egress_port = UNSET
        else:
            egress_port = self.egress_port

        endpoint_host: Union[None, Unset, str]
        if isinstance(self.endpoint_host, Unset):
            endpoint_host = UNSET
        else:
            endpoint_host = self.endpoint_host

        idle_gc_seconds: Union[None, Unset, int]
        if isinstance(self.idle_gc_seconds, Unset):
            idle_gc_seconds = UNSET
        else:
            idle_gc_seconds = self.idle_gc_seconds

        image_digest: Union[None, Unset, str]
        if isinstance(self.image_digest, Unset):
            image_digest = UNSET
        else:
            image_digest = self.image_digest

        isolation: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.isolation, Unset):
            isolation = self.isolation.to_dict()

        last_health_at: Union[None, Unset, str]
        if isinstance(self.last_health_at, Unset):
            last_health_at = UNSET
        elif isinstance(self.last_health_at, datetime.datetime):
            last_health_at = self.last_health_at.isoformat()
        else:
            last_health_at = self.last_health_at

        max_timeout_s: Union[None, Unset, int]
        if isinstance(self.max_timeout_s, Unset):
            max_timeout_s = UNSET
        else:
            max_timeout_s = self.max_timeout_s

        memory_mb: Union[None, Unset, int]
        if isinstance(self.memory_mb, Unset):
            memory_mb = UNSET
        else:
            memory_mb = self.memory_mb

        reason: Union[None, Unset, str]
        if isinstance(self.reason, Unset):
            reason = UNSET
        else:
            reason = self.reason

        release_channel: Union[None, Unset, str]
        if isinstance(self.release_channel, Unset):
            release_channel = UNSET
        else:
            release_channel = self.release_channel

        status: Union[None, Unset, str]
        if isinstance(self.status, Unset):
            status = UNSET
        else:
            status = self.status

        status_reason: Union[None, Unset, str]
        if isinstance(self.status_reason, Unset):
            status_reason = UNSET
        else:
            status_reason = self.status_reason

        updated_at: Union[None, Unset, str]
        if isinstance(self.updated_at, Unset):
            updated_at = UNSET
        elif isinstance(self.updated_at, datetime.datetime):
            updated_at = self.updated_at.isoformat()
        else:
            updated_at = self.updated_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "available": available,
                "entitled": entitled,
                "tier": tier,
            }
        )
        if agent_version is not UNSET:
            field_dict["agent_version"] = agent_version
        if contract_version is not UNSET:
            field_dict["contract_version"] = contract_version
        if cpu_millis is not UNSET:
            field_dict["cpu_millis"] = cpu_millis
        if created_at is not UNSET:
            field_dict["created_at"] = created_at
        if egress_allowlist is not UNSET:
            field_dict["egress_allowlist"] = egress_allowlist
        if egress_note is not UNSET:
            field_dict["egress_note"] = egress_note
        if egress_port is not UNSET:
            field_dict["egress_port"] = egress_port
        if endpoint_host is not UNSET:
            field_dict["endpoint_host"] = endpoint_host
        if idle_gc_seconds is not UNSET:
            field_dict["idle_gc_seconds"] = idle_gc_seconds
        if image_digest is not UNSET:
            field_dict["image_digest"] = image_digest
        if isolation is not UNSET:
            field_dict["isolation"] = isolation
        if last_health_at is not UNSET:
            field_dict["last_health_at"] = last_health_at
        if max_timeout_s is not UNSET:
            field_dict["max_timeout_s"] = max_timeout_s
        if memory_mb is not UNSET:
            field_dict["memory_mb"] = memory_mb
        if reason is not UNSET:
            field_dict["reason"] = reason
        if release_channel is not UNSET:
            field_dict["release_channel"] = release_channel
        if status is not UNSET:
            field_dict["status"] = status
        if status_reason is not UNSET:
            field_dict["status_reason"] = status_reason
        if updated_at is not UNSET:
            field_dict["updated_at"] = updated_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.app_runtime_out_isolation import AppRuntimeOutIsolation

        d = dict(src_dict)
        available = d.pop("available")

        entitled = d.pop("entitled")

        tier = d.pop("tier")

        def _parse_agent_version(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        agent_version = _parse_agent_version(d.pop("agent_version", UNSET))

        def _parse_contract_version(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        contract_version = _parse_contract_version(d.pop("contract_version", UNSET))

        def _parse_cpu_millis(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        cpu_millis = _parse_cpu_millis(d.pop("cpu_millis", UNSET))

        def _parse_created_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                created_at_type_0 = isoparse(data)

                return created_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        created_at = _parse_created_at(d.pop("created_at", UNSET))

        egress_allowlist = cast(list[str], d.pop("egress_allowlist", UNSET))

        def _parse_egress_note(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        egress_note = _parse_egress_note(d.pop("egress_note", UNSET))

        def _parse_egress_port(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        egress_port = _parse_egress_port(d.pop("egress_port", UNSET))

        def _parse_endpoint_host(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        endpoint_host = _parse_endpoint_host(d.pop("endpoint_host", UNSET))

        def _parse_idle_gc_seconds(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        idle_gc_seconds = _parse_idle_gc_seconds(d.pop("idle_gc_seconds", UNSET))

        def _parse_image_digest(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        image_digest = _parse_image_digest(d.pop("image_digest", UNSET))

        _isolation = d.pop("isolation", UNSET)
        isolation: Union[Unset, AppRuntimeOutIsolation]
        if isinstance(_isolation, Unset):
            isolation = UNSET
        else:
            isolation = AppRuntimeOutIsolation.from_dict(_isolation)

        def _parse_last_health_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_health_at_type_0 = isoparse(data)

                return last_health_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        last_health_at = _parse_last_health_at(d.pop("last_health_at", UNSET))

        def _parse_max_timeout_s(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        max_timeout_s = _parse_max_timeout_s(d.pop("max_timeout_s", UNSET))

        def _parse_memory_mb(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        memory_mb = _parse_memory_mb(d.pop("memory_mb", UNSET))

        def _parse_reason(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        reason = _parse_reason(d.pop("reason", UNSET))

        def _parse_release_channel(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        release_channel = _parse_release_channel(d.pop("release_channel", UNSET))

        def _parse_status(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        status = _parse_status(d.pop("status", UNSET))

        def _parse_status_reason(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        status_reason = _parse_status_reason(d.pop("status_reason", UNSET))

        def _parse_updated_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                updated_at_type_0 = isoparse(data)

                return updated_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        updated_at = _parse_updated_at(d.pop("updated_at", UNSET))

        app_runtime_out = cls(
            available=available,
            entitled=entitled,
            tier=tier,
            agent_version=agent_version,
            contract_version=contract_version,
            cpu_millis=cpu_millis,
            created_at=created_at,
            egress_allowlist=egress_allowlist,
            egress_note=egress_note,
            egress_port=egress_port,
            endpoint_host=endpoint_host,
            idle_gc_seconds=idle_gc_seconds,
            image_digest=image_digest,
            isolation=isolation,
            last_health_at=last_health_at,
            max_timeout_s=max_timeout_s,
            memory_mb=memory_mb,
            reason=reason,
            release_channel=release_channel,
            status=status,
            status_reason=status_reason,
            updated_at=updated_at,
        )

        app_runtime_out.additional_properties = d
        return app_runtime_out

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
