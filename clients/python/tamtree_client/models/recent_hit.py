import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.recent_hit_meta import RecentHitMeta


T = TypeVar("T", bound="RecentHit")


@_attrs_define
class RecentHit:
    """
    Attributes:
        id (str):
        kind (str):
        meta (RecentHitMeta):
        opened_at (datetime.datetime):
        subtitle (Union[None, str]):
        title (str):
        url (str):
    """

    id: str
    kind: str
    meta: "RecentHitMeta"
    opened_at: datetime.datetime
    subtitle: Union[None, str]
    title: str
    url: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        kind = self.kind

        meta = self.meta.to_dict()

        opened_at = self.opened_at.isoformat()

        subtitle: Union[None, str]
        subtitle = self.subtitle

        title = self.title

        url = self.url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "kind": kind,
                "meta": meta,
                "opened_at": opened_at,
                "subtitle": subtitle,
                "title": title,
                "url": url,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.recent_hit_meta import RecentHitMeta

        d = dict(src_dict)
        id = d.pop("id")

        kind = d.pop("kind")

        meta = RecentHitMeta.from_dict(d.pop("meta"))

        opened_at = isoparse(d.pop("opened_at"))

        def _parse_subtitle(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        subtitle = _parse_subtitle(d.pop("subtitle"))

        title = d.pop("title")

        url = d.pop("url")

        recent_hit = cls(
            id=id,
            kind=kind,
            meta=meta,
            opened_at=opened_at,
            subtitle=subtitle,
            title=title,
            url=url,
        )

        recent_hit.additional_properties = d
        return recent_hit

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
