import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="AppOut")


@_attrs_define
class AppOut:
    """
    Attributes:
        id (str):
        language (str):
        name (str):
        slug (str):
        source_kind (str):
        created_at (Union[None, Unset, datetime.datetime]):
        description (Union[None, Unset, str]):
        git_path (Union[None, Unset, str]):
        git_ref (Union[None, Unset, str]):
        git_repo_url (Union[None, Unset, str]):
        latest_version (Union[None, Unset, int]):
        updated_at (Union[None, Unset, datetime.datetime]):
    """

    id: str
    language: str
    name: str
    slug: str
    source_kind: str
    created_at: Union[None, Unset, datetime.datetime] = UNSET
    description: Union[None, Unset, str] = UNSET
    git_path: Union[None, Unset, str] = UNSET
    git_ref: Union[None, Unset, str] = UNSET
    git_repo_url: Union[None, Unset, str] = UNSET
    latest_version: Union[None, Unset, int] = UNSET
    updated_at: Union[None, Unset, datetime.datetime] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        language = self.language

        name = self.name

        slug = self.slug

        source_kind = self.source_kind

        created_at: Union[None, Unset, str]
        if isinstance(self.created_at, Unset):
            created_at = UNSET
        elif isinstance(self.created_at, datetime.datetime):
            created_at = self.created_at.isoformat()
        else:
            created_at = self.created_at

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        git_path: Union[None, Unset, str]
        if isinstance(self.git_path, Unset):
            git_path = UNSET
        else:
            git_path = self.git_path

        git_ref: Union[None, Unset, str]
        if isinstance(self.git_ref, Unset):
            git_ref = UNSET
        else:
            git_ref = self.git_ref

        git_repo_url: Union[None, Unset, str]
        if isinstance(self.git_repo_url, Unset):
            git_repo_url = UNSET
        else:
            git_repo_url = self.git_repo_url

        latest_version: Union[None, Unset, int]
        if isinstance(self.latest_version, Unset):
            latest_version = UNSET
        else:
            latest_version = self.latest_version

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
                "id": id,
                "language": language,
                "name": name,
                "slug": slug,
                "source_kind": source_kind,
            }
        )
        if created_at is not UNSET:
            field_dict["created_at"] = created_at
        if description is not UNSET:
            field_dict["description"] = description
        if git_path is not UNSET:
            field_dict["git_path"] = git_path
        if git_ref is not UNSET:
            field_dict["git_ref"] = git_ref
        if git_repo_url is not UNSET:
            field_dict["git_repo_url"] = git_repo_url
        if latest_version is not UNSET:
            field_dict["latest_version"] = latest_version
        if updated_at is not UNSET:
            field_dict["updated_at"] = updated_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        language = d.pop("language")

        name = d.pop("name")

        slug = d.pop("slug")

        source_kind = d.pop("source_kind")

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

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_git_path(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        git_path = _parse_git_path(d.pop("git_path", UNSET))

        def _parse_git_ref(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        git_ref = _parse_git_ref(d.pop("git_ref", UNSET))

        def _parse_git_repo_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        git_repo_url = _parse_git_repo_url(d.pop("git_repo_url", UNSET))

        def _parse_latest_version(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        latest_version = _parse_latest_version(d.pop("latest_version", UNSET))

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

        app_out = cls(
            id=id,
            language=language,
            name=name,
            slug=slug,
            source_kind=source_kind,
            created_at=created_at,
            description=description,
            git_path=git_path,
            git_ref=git_ref,
            git_repo_url=git_repo_url,
            latest_version=latest_version,
            updated_at=updated_at,
        )

        app_out.additional_properties = d
        return app_out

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
