from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="RequiredService")


@_attrs_define
class RequiredService:
    """A service an extension needs (C4): a Docker Compose profile for running
    it locally, and a link to its cloud setup.

        Attributes:
            cloud_docs_url (Union[None, Unset, str]):
            docker_profile (Union[None, Unset, str]):
    """

    cloud_docs_url: Union[None, Unset, str] = UNSET
    docker_profile: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        cloud_docs_url: Union[None, Unset, str]
        if isinstance(self.cloud_docs_url, Unset):
            cloud_docs_url = UNSET
        else:
            cloud_docs_url = self.cloud_docs_url

        docker_profile: Union[None, Unset, str]
        if isinstance(self.docker_profile, Unset):
            docker_profile = UNSET
        else:
            docker_profile = self.docker_profile

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if cloud_docs_url is not UNSET:
            field_dict["cloud_docs_url"] = cloud_docs_url
        if docker_profile is not UNSET:
            field_dict["docker_profile"] = docker_profile

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_cloud_docs_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        cloud_docs_url = _parse_cloud_docs_url(d.pop("cloud_docs_url", UNSET))

        def _parse_docker_profile(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        docker_profile = _parse_docker_profile(d.pop("docker_profile", UNSET))

        required_service = cls(
            cloud_docs_url=cloud_docs_url,
            docker_profile=docker_profile,
        )

        return required_service
