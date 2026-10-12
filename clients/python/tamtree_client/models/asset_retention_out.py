from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.retention_preview import RetentionPreview


T = TypeVar("T", bound="AssetRetentionOut")


@_attrs_define
class AssetRetentionOut:
    """Output retention (AD4, D8): run outputs not used for `retention_days`
    move to the trash, then leave it after the trash window. Uploads and
    `keep`-tagged files are exempt. `retention_days` null = off (the default).
    `preview` answers for `?days=`, else for the current setting.

        Attributes:
            keep_tag (str):
            preview (Union['RetentionPreview', None]):
            retention_days (Union[None, int]):
    """

    keep_tag: str
    preview: Union["RetentionPreview", None]
    retention_days: Union[None, int]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.retention_preview import RetentionPreview

        keep_tag = self.keep_tag

        preview: Union[None, dict[str, Any]]
        if isinstance(self.preview, RetentionPreview):
            preview = self.preview.to_dict()
        else:
            preview = self.preview

        retention_days: Union[None, int]
        retention_days = self.retention_days

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "keep_tag": keep_tag,
                "preview": preview,
                "retention_days": retention_days,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.retention_preview import RetentionPreview

        d = dict(src_dict)
        keep_tag = d.pop("keep_tag")

        def _parse_preview(data: object) -> Union["RetentionPreview", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                preview_type_0 = RetentionPreview.from_dict(data)

                return preview_type_0
            except:  # noqa: E722
                pass
            return cast(Union["RetentionPreview", None], data)

        preview = _parse_preview(d.pop("preview"))

        def _parse_retention_days(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        retention_days = _parse_retention_days(d.pop("retention_days"))

        asset_retention_out = cls(
            keep_tag=keep_tag,
            preview=preview,
            retention_days=retention_days,
        )

        asset_retention_out.additional_properties = d
        return asset_retention_out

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
