from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="DownloadBlock")


@_attrs_define
class DownloadBlock:
    """A file the browser saves — a CloudFormation template, a config file.

    Attributes:
        body (str):
        filename (str):
        label (str):
        kind (Union[Literal['download'], Unset]):  Default: 'download'.
        media_type (Union[Unset, str]):  Default: 'text/plain'.
    """

    body: str
    filename: str
    label: str
    kind: Union[Literal["download"], Unset] = "download"
    media_type: Union[Unset, str] = "text/plain"

    def to_dict(self) -> dict[str, Any]:
        body = self.body

        filename = self.filename

        label = self.label

        kind = self.kind

        media_type = self.media_type

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "body": body,
                "filename": filename,
                "label": label,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind
        if media_type is not UNSET:
            field_dict["media_type"] = media_type

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        body = d.pop("body")

        filename = d.pop("filename")

        label = d.pop("label")

        kind = cast(Union[Literal["download"], Unset], d.pop("kind", UNSET))
        if kind != "download" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'download', got '{kind}'")

        media_type = d.pop("media_type", UNSET)

        download_block = cls(
            body=body,
            filename=filename,
            label=label,
            kind=kind,
            media_type=media_type,
        )

        return download_block
