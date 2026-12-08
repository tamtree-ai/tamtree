from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.s3_source_credential_type_type_0 import S3SourceCredentialTypeType0
from ..types import UNSET, Unset

T = TypeVar("T", bound="S3Source")


@_attrs_define
class S3Source:
    """Where an external file lives: an object in the customer's S3, read with
    `credential_id`, a connection of the same workspace.

    `credential_type` and `region` may be left out by code that knows only the
    connection's id (a step param picks it): the reader then takes the kind
    from the connection's fields and the region from its default.

        Attributes:
            bucket (str):
            credential_id (str):
            key (str):
            kind (Literal['s3']):
            credential_type (Union[None, S3SourceCredentialTypeType0, Unset]):
            region (Union[None, Unset, str]):
            version_id (Union[None, Unset, str]):
    """

    bucket: str
    credential_id: str
    key: str
    kind: Literal["s3"]
    credential_type: Union[None, S3SourceCredentialTypeType0, Unset] = UNSET
    region: Union[None, Unset, str] = UNSET
    version_id: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        bucket = self.bucket

        credential_id = self.credential_id

        key = self.key

        kind = self.kind

        credential_type: Union[None, Unset, str]
        if isinstance(self.credential_type, Unset):
            credential_type = UNSET
        elif isinstance(self.credential_type, S3SourceCredentialTypeType0):
            credential_type = self.credential_type.value
        else:
            credential_type = self.credential_type

        region: Union[None, Unset, str]
        if isinstance(self.region, Unset):
            region = UNSET
        else:
            region = self.region

        version_id: Union[None, Unset, str]
        if isinstance(self.version_id, Unset):
            version_id = UNSET
        else:
            version_id = self.version_id

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "bucket": bucket,
                "credential_id": credential_id,
                "key": key,
                "kind": kind,
            }
        )
        if credential_type is not UNSET:
            field_dict["credential_type"] = credential_type
        if region is not UNSET:
            field_dict["region"] = region
        if version_id is not UNSET:
            field_dict["version_id"] = version_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        bucket = d.pop("bucket")

        credential_id = d.pop("credential_id")

        key = d.pop("key")

        kind = cast(Literal["s3"], d.pop("kind"))
        if kind != "s3":
            raise ValueError(f"kind must match const 's3', got '{kind}'")

        def _parse_credential_type(data: object) -> Union[None, S3SourceCredentialTypeType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                credential_type_type_0 = S3SourceCredentialTypeType0(data)

                return credential_type_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, S3SourceCredentialTypeType0, Unset], data)

        credential_type = _parse_credential_type(d.pop("credential_type", UNSET))

        def _parse_region(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        region = _parse_region(d.pop("region", UNSET))

        def _parse_version_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        version_id = _parse_version_id(d.pop("version_id", UNSET))

        s3_source = cls(
            bucket=bucket,
            credential_id=credential_id,
            key=key,
            kind=kind,
            credential_type=credential_type,
            region=region,
            version_id=version_id,
        )

        return s3_source
