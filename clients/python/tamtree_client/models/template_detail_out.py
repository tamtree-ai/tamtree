from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.catalog_author_out import CatalogAuthorOut
    from ..models.catalog_requires_out import CatalogRequiresOut
    from ..models.catalog_stats_out import CatalogStatsOut
    from ..models.missing_out import MissingOut
    from ..models.resource_summary import ResourceSummary
    from ..models.shape_out import ShapeOut


T = TypeVar("T", bound="TemplateDetailOut")


@_attrs_define
class TemplateDetailOut:
    """
    Attributes:
        author (CatalogAuthorOut):
        category (str):
        description (str):
        homepage (Union[None, str]):
        id (str):
        integrations (list[str]):
        license_ (Union[None, str]):
        missing (list['MissingOut']):
        name (str):
        package_url (str):
        primitives (list[str]):
        readiness (str):
        readme (str):
        requires (CatalogRequiresOut): Mirrors `TemplateRequires` (catalog spec §6 `requires`) — drives
            readiness locally; `tools` is informational and never blocks (§8).
        resources (list['ResourceSummary']):
        setup_minutes (int):
        shape (Union['ShapeOut', None]):
        summary (str):
        tags (list[str]):
        title (str):
        trust (str):
        version (str):
        published_at (Union[None, Unset, str]):
        published_by (Union[None, Unset, str]):
        stats (Union['CatalogStatsOut', None, Unset]):
        template_id (Union[None, Unset, str]):
        updated_at (Union[None, Unset, str]):
        vote_url (Union[None, Unset, str]):
    """

    author: "CatalogAuthorOut"
    category: str
    description: str
    homepage: Union[None, str]
    id: str
    integrations: list[str]
    license_: Union[None, str]
    missing: list["MissingOut"]
    name: str
    package_url: str
    primitives: list[str]
    readiness: str
    readme: str
    requires: "CatalogRequiresOut"
    resources: list["ResourceSummary"]
    setup_minutes: int
    shape: Union["ShapeOut", None]
    summary: str
    tags: list[str]
    title: str
    trust: str
    version: str
    published_at: Union[None, Unset, str] = UNSET
    published_by: Union[None, Unset, str] = UNSET
    stats: Union["CatalogStatsOut", None, Unset] = UNSET
    template_id: Union[None, Unset, str] = UNSET
    updated_at: Union[None, Unset, str] = UNSET
    vote_url: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.catalog_stats_out import CatalogStatsOut
        from ..models.shape_out import ShapeOut

        author = self.author.to_dict()

        category = self.category

        description = self.description

        homepage: Union[None, str]
        homepage = self.homepage

        id = self.id

        integrations = self.integrations

        license_: Union[None, str]
        license_ = self.license_

        missing = []
        for missing_item_data in self.missing:
            missing_item = missing_item_data.to_dict()
            missing.append(missing_item)

        name = self.name

        package_url = self.package_url

        primitives = self.primitives

        readiness = self.readiness

        readme = self.readme

        requires = self.requires.to_dict()

        resources = []
        for resources_item_data in self.resources:
            resources_item = resources_item_data.to_dict()
            resources.append(resources_item)

        setup_minutes = self.setup_minutes

        shape: Union[None, dict[str, Any]]
        if isinstance(self.shape, ShapeOut):
            shape = self.shape.to_dict()
        else:
            shape = self.shape

        summary = self.summary

        tags = self.tags

        title = self.title

        trust = self.trust

        version = self.version

        published_at: Union[None, Unset, str]
        if isinstance(self.published_at, Unset):
            published_at = UNSET
        else:
            published_at = self.published_at

        published_by: Union[None, Unset, str]
        if isinstance(self.published_by, Unset):
            published_by = UNSET
        else:
            published_by = self.published_by

        stats: Union[None, Unset, dict[str, Any]]
        if isinstance(self.stats, Unset):
            stats = UNSET
        elif isinstance(self.stats, CatalogStatsOut):
            stats = self.stats.to_dict()
        else:
            stats = self.stats

        template_id: Union[None, Unset, str]
        if isinstance(self.template_id, Unset):
            template_id = UNSET
        else:
            template_id = self.template_id

        updated_at: Union[None, Unset, str]
        if isinstance(self.updated_at, Unset):
            updated_at = UNSET
        else:
            updated_at = self.updated_at

        vote_url: Union[None, Unset, str]
        if isinstance(self.vote_url, Unset):
            vote_url = UNSET
        else:
            vote_url = self.vote_url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "author": author,
                "category": category,
                "description": description,
                "homepage": homepage,
                "id": id,
                "integrations": integrations,
                "license": license_,
                "missing": missing,
                "name": name,
                "package_url": package_url,
                "primitives": primitives,
                "readiness": readiness,
                "readme": readme,
                "requires": requires,
                "resources": resources,
                "setup_minutes": setup_minutes,
                "shape": shape,
                "summary": summary,
                "tags": tags,
                "title": title,
                "trust": trust,
                "version": version,
            }
        )
        if published_at is not UNSET:
            field_dict["published_at"] = published_at
        if published_by is not UNSET:
            field_dict["published_by"] = published_by
        if stats is not UNSET:
            field_dict["stats"] = stats
        if template_id is not UNSET:
            field_dict["template_id"] = template_id
        if updated_at is not UNSET:
            field_dict["updated_at"] = updated_at
        if vote_url is not UNSET:
            field_dict["vote_url"] = vote_url

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_author_out import CatalogAuthorOut
        from ..models.catalog_requires_out import CatalogRequiresOut
        from ..models.catalog_stats_out import CatalogStatsOut
        from ..models.missing_out import MissingOut
        from ..models.resource_summary import ResourceSummary
        from ..models.shape_out import ShapeOut

        d = dict(src_dict)
        author = CatalogAuthorOut.from_dict(d.pop("author"))

        category = d.pop("category")

        description = d.pop("description")

        def _parse_homepage(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        homepage = _parse_homepage(d.pop("homepage"))

        id = d.pop("id")

        integrations = cast(list[str], d.pop("integrations"))

        def _parse_license_(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        license_ = _parse_license_(d.pop("license"))

        missing = []
        _missing = d.pop("missing")
        for missing_item_data in _missing:
            missing_item = MissingOut.from_dict(missing_item_data)

            missing.append(missing_item)

        name = d.pop("name")

        package_url = d.pop("package_url")

        primitives = cast(list[str], d.pop("primitives"))

        readiness = d.pop("readiness")

        readme = d.pop("readme")

        requires = CatalogRequiresOut.from_dict(d.pop("requires"))

        resources = []
        _resources = d.pop("resources")
        for resources_item_data in _resources:
            resources_item = ResourceSummary.from_dict(resources_item_data)

            resources.append(resources_item)

        setup_minutes = d.pop("setup_minutes")

        def _parse_shape(data: object) -> Union["ShapeOut", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                shape_type_0 = ShapeOut.from_dict(data)

                return shape_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ShapeOut", None], data)

        shape = _parse_shape(d.pop("shape"))

        summary = d.pop("summary")

        tags = cast(list[str], d.pop("tags"))

        title = d.pop("title")

        trust = d.pop("trust")

        version = d.pop("version")

        def _parse_published_at(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        published_at = _parse_published_at(d.pop("published_at", UNSET))

        def _parse_published_by(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        published_by = _parse_published_by(d.pop("published_by", UNSET))

        def _parse_stats(data: object) -> Union["CatalogStatsOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                stats_type_0 = CatalogStatsOut.from_dict(data)

                return stats_type_0
            except:  # noqa: E722
                pass
            return cast(Union["CatalogStatsOut", None, Unset], data)

        stats = _parse_stats(d.pop("stats", UNSET))

        def _parse_template_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        template_id = _parse_template_id(d.pop("template_id", UNSET))

        def _parse_updated_at(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        updated_at = _parse_updated_at(d.pop("updated_at", UNSET))

        def _parse_vote_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        vote_url = _parse_vote_url(d.pop("vote_url", UNSET))

        template_detail_out = cls(
            author=author,
            category=category,
            description=description,
            homepage=homepage,
            id=id,
            integrations=integrations,
            license_=license_,
            missing=missing,
            name=name,
            package_url=package_url,
            primitives=primitives,
            readiness=readiness,
            readme=readme,
            requires=requires,
            resources=resources,
            setup_minutes=setup_minutes,
            shape=shape,
            summary=summary,
            tags=tags,
            title=title,
            trust=trust,
            version=version,
            published_at=published_at,
            published_by=published_by,
            stats=stats,
            template_id=template_id,
            updated_at=updated_at,
            vote_url=vote_url,
        )

        template_detail_out.additional_properties = d
        return template_detail_out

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
