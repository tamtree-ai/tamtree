from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CatalogStatsOut")


@_attrs_define
class CatalogStatsOut:
    """Download stats, registry tiers only — a bundled or workspace template has no
    downloads to report, and `None` is how the card knows to render nothing
    rather than a zero.

        Attributes:
            downloads (Union[None, Unset, int]):
            downloads_90d (Union[None, Unset, int]):
            measured_at (Union[None, Unset, str]):
            vote_score (Union[None, Unset, float]):
            votes (Union[None, Unset, int]):
    """

    downloads: Union[None, Unset, int] = UNSET
    downloads_90d: Union[None, Unset, int] = UNSET
    measured_at: Union[None, Unset, str] = UNSET
    vote_score: Union[None, Unset, float] = UNSET
    votes: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        downloads: Union[None, Unset, int]
        if isinstance(self.downloads, Unset):
            downloads = UNSET
        else:
            downloads = self.downloads

        downloads_90d: Union[None, Unset, int]
        if isinstance(self.downloads_90d, Unset):
            downloads_90d = UNSET
        else:
            downloads_90d = self.downloads_90d

        measured_at: Union[None, Unset, str]
        if isinstance(self.measured_at, Unset):
            measured_at = UNSET
        else:
            measured_at = self.measured_at

        vote_score: Union[None, Unset, float]
        if isinstance(self.vote_score, Unset):
            vote_score = UNSET
        else:
            vote_score = self.vote_score

        votes: Union[None, Unset, int]
        if isinstance(self.votes, Unset):
            votes = UNSET
        else:
            votes = self.votes

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if downloads is not UNSET:
            field_dict["downloads"] = downloads
        if downloads_90d is not UNSET:
            field_dict["downloads_90d"] = downloads_90d
        if measured_at is not UNSET:
            field_dict["measured_at"] = measured_at
        if vote_score is not UNSET:
            field_dict["vote_score"] = vote_score
        if votes is not UNSET:
            field_dict["votes"] = votes

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_downloads(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        downloads = _parse_downloads(d.pop("downloads", UNSET))

        def _parse_downloads_90d(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        downloads_90d = _parse_downloads_90d(d.pop("downloads_90d", UNSET))

        def _parse_measured_at(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        measured_at = _parse_measured_at(d.pop("measured_at", UNSET))

        def _parse_vote_score(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        vote_score = _parse_vote_score(d.pop("vote_score", UNSET))

        def _parse_votes(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        votes = _parse_votes(d.pop("votes", UNSET))

        catalog_stats_out = cls(
            downloads=downloads,
            downloads_90d=downloads_90d,
            measured_at=measured_at,
            vote_score=vote_score,
            votes=votes,
        )

        catalog_stats_out.additional_properties = d
        return catalog_stats_out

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
