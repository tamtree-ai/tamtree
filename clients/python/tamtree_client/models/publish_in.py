from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.publish_in_files import PublishInFiles
    from ..models.publish_in_manifest import PublishInManifest


T = TypeVar("T", bound="PublishIn")


@_attrs_define
class PublishIn:
    """One tree, one manifest.

    `files` maps a repo-relative path to **base64** content. Base64 rather than
    text because an App may legitimately contain a binary fixture, and a JSON
    string cannot carry arbitrary bytes — encoding at the edge beats discovering
    at build time that a file was mangled in transit.

        Attributes:
            files (PublishInFiles):
            manifest (PublishInManifest):
            label (Union[None, Unset, str]):
            source_ref (Union[None, Unset, str]):
    """

    files: "PublishInFiles"
    manifest: "PublishInManifest"
    label: Union[None, Unset, str] = UNSET
    source_ref: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        files = self.files.to_dict()

        manifest = self.manifest.to_dict()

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

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "files": files,
                "manifest": manifest,
            }
        )
        if label is not UNSET:
            field_dict["label"] = label
        if source_ref is not UNSET:
            field_dict["source_ref"] = source_ref

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.publish_in_files import PublishInFiles
        from ..models.publish_in_manifest import PublishInManifest

        d = dict(src_dict)
        files = PublishInFiles.from_dict(d.pop("files"))

        manifest = PublishInManifest.from_dict(d.pop("manifest"))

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

        publish_in = cls(
            files=files,
            manifest=manifest,
            label=label,
            source_ref=source_ref,
        )

        publish_in.additional_properties = d
        return publish_in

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
