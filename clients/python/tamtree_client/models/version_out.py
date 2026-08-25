import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="VersionOut")


@_attrs_define
class VersionOut:
    """
    Attributes:
        content_hash (str):
        entrypoints (list[str]):
        id (str):
        status (str):
        version (int):
        built_at (Union[None, Unset, datetime.datetime]):
        created (Union[Unset, bool]):  Default: True.
        created_at (Union[None, Unset, datetime.datetime]):
        image_digest (Union[None, Unset, str]):
        label (Union[None, Unset, str]):
        source_ref (Union[None, Unset, str]):
        status_reason (Union[None, Unset, str]):
    """

    content_hash: str
    entrypoints: list[str]
    id: str
    status: str
    version: int
    built_at: Union[None, Unset, datetime.datetime] = UNSET
    created: Union[Unset, bool] = True
    created_at: Union[None, Unset, datetime.datetime] = UNSET
    image_digest: Union[None, Unset, str] = UNSET
    label: Union[None, Unset, str] = UNSET
    source_ref: Union[None, Unset, str] = UNSET
    status_reason: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_hash = self.content_hash

        entrypoints = self.entrypoints

        id = self.id

        status = self.status

        version = self.version

        built_at: Union[None, Unset, str]
        if isinstance(self.built_at, Unset):
            built_at = UNSET
        elif isinstance(self.built_at, datetime.datetime):
            built_at = self.built_at.isoformat()
        else:
            built_at = self.built_at

        created = self.created

        created_at: Union[None, Unset, str]
        if isinstance(self.created_at, Unset):
            created_at = UNSET
        elif isinstance(self.created_at, datetime.datetime):
            created_at = self.created_at.isoformat()
        else:
            created_at = self.created_at

        image_digest: Union[None, Unset, str]
        if isinstance(self.image_digest, Unset):
            image_digest = UNSET
        else:
            image_digest = self.image_digest

        label: Union[None, Unset, str]
        if isinstance(self.label, Unset):
            label = UNSET
        else:
            label = self.label

        source_ref: Union[None, Unset, str]
        if isinstance(self.source_ref, Unset):
            source_ref = UNSET
        else:
            source_ref = self.source_ref

        status_reason: Union[None, Unset, str]
        if isinstance(self.status_reason, Unset):
            status_reason = UNSET
        else:
            status_reason = self.status_reason

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content_hash": content_hash,
                "entrypoints": entrypoints,
                "id": id,
                "status": status,
                "version": version,
            }
        )
        if built_at is not UNSET:
            field_dict["built_at"] = built_at
        if created is not UNSET:
            field_dict["created"] = created
        if created_at is not UNSET:
            field_dict["created_at"] = created_at
        if image_digest is not UNSET:
            field_dict["image_digest"] = image_digest
        if label is not UNSET:
            field_dict["label"] = label
        if source_ref is not UNSET:
            field_dict["source_ref"] = source_ref
        if status_reason is not UNSET:
            field_dict["status_reason"] = status_reason

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        content_hash = d.pop("content_hash")

        entrypoints = cast(list[str], d.pop("entrypoints"))

        id = d.pop("id")

        status = d.pop("status")

        version = d.pop("version")

        def _parse_built_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                built_at_type_0 = isoparse(data)

                return built_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        built_at = _parse_built_at(d.pop("built_at", UNSET))

        created = d.pop("created", UNSET)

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

        def _parse_image_digest(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        image_digest = _parse_image_digest(d.pop("image_digest", UNSET))

        def _parse_label(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        label = _parse_label(d.pop("label", UNSET))

        def _parse_source_ref(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        source_ref = _parse_source_ref(d.pop("source_ref", UNSET))

        def _parse_status_reason(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        status_reason = _parse_status_reason(d.pop("status_reason", UNSET))

        version_out = cls(
            content_hash=content_hash,
            entrypoints=entrypoints,
            id=id,
            status=status,
            version=version,
            built_at=built_at,
            created=created,
            created_at=created_at,
            image_digest=image_digest,
            label=label,
            source_ref=source_ref,
            status_reason=status_reason,
        )

        version_out.additional_properties = d
        return version_out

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
