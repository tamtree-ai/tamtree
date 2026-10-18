from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.s3_source_credential_type import S3SourceCredentialType
from ..types import UNSET, Unset

T = TypeVar("T", bound="S3Source")


@_attrs_define
class S3Source:
    """Where an external file lives: an object in the customer's S3, read with
    `credential_id`, a connection of the same workspace, of `credential_type`
    (a credential is stored as fields alone, so the ref says which kind).

        Attributes:
            bucket (str):
            credential_id (str):
            credential_type (S3SourceCredentialType):
            key (str):
            kind (Literal['s3']):
            region (str):
            version_id (Union[None, Unset, str]):
    """

    bucket: str
    credential_id: str
    credential_type: S3SourceCredentialType
    key: str
    kind: Literal["s3"]
    region: str
    version_id: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        bucket = self.bucket

        credential_id = self.credential_id

        credential_type = self.credential_type.value

        key = self.key

        kind = self.kind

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
                "credential_type": credential_type,
                "key": key,
                "kind": kind,
                "region": region,
            }
        )
        if version_id is not UNSET:
            field_dict["version_id"] = version_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        bucket = d.pop("bucket")

        credential_id = d.pop("credential_id")

        credential_type = S3SourceCredentialType(d.pop("credential_type"))

        key = d.pop("key")

        kind = cast(Literal["s3"], d.pop("kind"))
        if kind != "s3":
            raise ValueError(f"kind must match const 's3', got '{kind}'")

        region = d.pop("region")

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
            credential_type=credential_type,
            key=key,
            kind=kind,
            region=region,
            version_id=version_id,
        )

        return s3_source
