from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="AppIn")


@_attrs_define
class AppIn:
    """
    Attributes:
        name (str):
        slug (str):
        description (Union[None, Unset, str]):
        git_path (Union[None, Unset, str]):
        git_ref (Union[None, Unset, str]):
        git_repo_url (Union[None, Unset, str]):
        language (Union[Unset, str]):  Default: 'python'.
        source_kind (Union[Unset, str]):  Default: 'editor'.
    """

    name: str
    slug: str
    description: Union[None, Unset, str] = UNSET
    git_path: Union[None, Unset, str] = UNSET
    git_ref: Union[None, Unset, str] = UNSET
    git_repo_url: Union[None, Unset, str] = UNSET
    language: Union[Unset, str] = "python"
    source_kind: Union[Unset, str] = "editor"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        slug = self.slug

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

        language = self.language

        source_kind = self.source_kind

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "slug": slug,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description
        if git_path is not UNSET:
            field_dict["git_path"] = git_path
        if git_ref is not UNSET:
            field_dict["git_ref"] = git_ref
        if git_repo_url is not UNSET:
            field_dict["git_repo_url"] = git_repo_url
        if language is not UNSET:
            field_dict["language"] = language
        if source_kind is not UNSET:
            field_dict["source_kind"] = source_kind

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        slug = d.pop("slug")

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

        language = d.pop("language", UNSET)

        source_kind = d.pop("source_kind", UNSET)

        app_in = cls(
            name=name,
            slug=slug,
            description=description,
            git_path=git_path,
            git_ref=git_ref,
            git_repo_url=git_repo_url,
            language=language,
            source_kind=source_kind,
        )

        app_in.additional_properties = d
        return app_in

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
