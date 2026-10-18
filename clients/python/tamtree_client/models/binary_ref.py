from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.s3_source import S3Source
    from ..models.url_source import UrlSource


T = TypeVar("T", bound="BinaryRef")


@_attrs_define
class BinaryRef:
    """Reference to binary payload in the object store — never inline bytes.

    With `source` set the bytes start outside Tamtree (ADR 0010): `storage_key`
    is then where they are stored *if* a step reads them, in the run's scratch
    prefix, and `get_binary` fetches them from `source` the first time. Only
    platform code that makes such a ref signs it (`source_sig`); a `source`
    without a valid signature is never read, so an item a Code node or a
    webhook shaped cannot make Tamtree fetch on its behalf.

        Attributes:
            id (str):
            mime_type (str):
            size_bytes (int):
            storage_key (str):
            file_name (Union[None, Unset, str]):
            source (Union['S3Source', 'UrlSource', None, Unset]):
            source_sig (Union[None, Unset, str]):
    """

    id: str
    mime_type: str
    size_bytes: int
    storage_key: str
    file_name: Union[None, Unset, str] = UNSET
    source: Union["S3Source", "UrlSource", None, Unset] = UNSET
    source_sig: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.s3_source import S3Source
        from ..models.url_source import UrlSource

        id = self.id

        mime_type = self.mime_type

        size_bytes = self.size_bytes

        storage_key = self.storage_key

        file_name: Union[None, Unset, str]
        if isinstance(self.file_name, Unset):
            file_name = UNSET
        else:
            file_name = self.file_name

        source: Union[None, Unset, dict[str, Any]]
        if isinstance(self.source, Unset):
            source = UNSET
        elif isinstance(self.source, UrlSource):
            source = self.source.to_dict()
        elif isinstance(self.source, S3Source):
            source = self.source.to_dict()
        else:
            source = self.source

        source_sig: Union[None, Unset, str]
        if isinstance(self.source_sig, Unset):
            source_sig = UNSET
        else:
            source_sig = self.source_sig

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "mime_type": mime_type,
                "size_bytes": size_bytes,
                "storage_key": storage_key,
            }
        )
        if file_name is not UNSET:
            field_dict["file_name"] = file_name
        if source is not UNSET:
            field_dict["source"] = source
        if source_sig is not UNSET:
            field_dict["source_sig"] = source_sig

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.s3_source import S3Source
        from ..models.url_source import UrlSource

        d = dict(src_dict)
        id = d.pop("id")

        mime_type = d.pop("mime_type")

        size_bytes = d.pop("size_bytes")

        storage_key = d.pop("storage_key")

        def _parse_file_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        file_name = _parse_file_name(d.pop("file_name", UNSET))

        def _parse_source(data: object) -> Union["S3Source", "UrlSource", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                source_type_0_type_0 = UrlSource.from_dict(data)

                return source_type_0_type_0
            except:  # noqa: E722
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                source_type_0_type_1 = S3Source.from_dict(data)

                return source_type_0_type_1
            except:  # noqa: E722
                pass
            return cast(Union["S3Source", "UrlSource", None, Unset], data)

        source = _parse_source(d.pop("source", UNSET))

        def _parse_source_sig(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        source_sig = _parse_source_sig(d.pop("source_sig", UNSET))

        binary_ref = cls(
            id=id,
            mime_type=mime_type,
            size_bytes=size_bytes,
            storage_key=storage_key,
            file_name=file_name,
            source=source,
            source_sig=source_sig,
        )

        binary_ref.additional_properties = d
        return binary_ref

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
