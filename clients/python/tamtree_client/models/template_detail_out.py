from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.catalog_author_out import CatalogAuthorOut
    from ..models.catalog_requires_out import CatalogRequiresOut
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
        stats (Union[Unset, None]):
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
    stats: Union[Unset, None] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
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

        stats = self.stats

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
        if stats is not UNSET:
            field_dict["stats"] = stats

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_author_out import CatalogAuthorOut
        from ..models.catalog_requires_out import CatalogRequiresOut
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

        stats = d.pop("stats", UNSET)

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
            stats=stats,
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
