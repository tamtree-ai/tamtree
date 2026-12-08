from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.catalog_prefill_out import CatalogPrefillOut
    from ..models.published_entry_out import PublishedEntryOut
    from ..models.resource_summary import ResourceSummary
    from ..models.shape_out import ShapeOut
    from ..models.stripped_out import StrippedOut


T = TypeVar("T", bound="PublishPreviewOut")


@_attrs_define
class PublishPreviewOut:
    """Everything the publish modal needs, in one read-only call.

    It exists because none of the three things the modal shows can be reached
    from a flow id with the other endpoints: `POST /templates/inspect`
    parses a package the caller already holds (`data_base64`/`url`/`gallery`),
    and neither the derived catalog nor the cover's shape is computable in the
    browser — both are server code. Round-tripping the zip out through
    `GET /flows/{id}/export` and back in as base64 would still answer only the
    first of the three.

        Attributes:
            catalog (CatalogPrefillOut): The derived catalog metadata, handed over as the modal's starting form values.
                Every
                field is editable there, and what comes back is `PublishRequest.catalog`.
            flow_id (str):
            name (str):
            published (Union['PublishedEntryOut', None]):
            resources (list['ResourceSummary']):
            shape (Union['ShapeOut', None]):
            slug (str):
            stripped (list['StrippedOut']):
            version (str):
    """

    catalog: "CatalogPrefillOut"
    flow_id: str
    name: str
    published: Union["PublishedEntryOut", None]
    resources: list["ResourceSummary"]
    shape: Union["ShapeOut", None]
    slug: str
    stripped: list["StrippedOut"]
    version: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.published_entry_out import PublishedEntryOut
        from ..models.shape_out import ShapeOut

        catalog = self.catalog.to_dict()

        flow_id = self.flow_id

        name = self.name

        published: Union[None, dict[str, Any]]
        if isinstance(self.published, PublishedEntryOut):
            published = self.published.to_dict()
        else:
            published = self.published

        resources = []
        for resources_item_data in self.resources:
            resources_item = resources_item_data.to_dict()
            resources.append(resources_item)

        shape: Union[None, dict[str, Any]]
        if isinstance(self.shape, ShapeOut):
            shape = self.shape.to_dict()
        else:
            shape = self.shape

        slug = self.slug

        stripped = []
        for stripped_item_data in self.stripped:
            stripped_item = stripped_item_data.to_dict()
            stripped.append(stripped_item)

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "catalog": catalog,
                "flow_id": flow_id,
                "name": name,
                "published": published,
                "resources": resources,
                "shape": shape,
                "slug": slug,
                "stripped": stripped,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_prefill_out import CatalogPrefillOut
        from ..models.published_entry_out import PublishedEntryOut
        from ..models.resource_summary import ResourceSummary
        from ..models.shape_out import ShapeOut
        from ..models.stripped_out import StrippedOut

        d = dict(src_dict)
        catalog = CatalogPrefillOut.from_dict(d.pop("catalog"))

        flow_id = d.pop("flow_id")

        name = d.pop("name")

        def _parse_published(data: object) -> Union["PublishedEntryOut", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                published_type_0 = PublishedEntryOut.from_dict(data)

                return published_type_0
            except:  # noqa: E722
                pass
            return cast(Union["PublishedEntryOut", None], data)

        published = _parse_published(d.pop("published"))

        resources = []
        _resources = d.pop("resources")
        for resources_item_data in _resources:
            resources_item = ResourceSummary.from_dict(resources_item_data)

            resources.append(resources_item)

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

        slug = d.pop("slug")

        stripped = []
        _stripped = d.pop("stripped")
        for stripped_item_data in _stripped:
            stripped_item = StrippedOut.from_dict(stripped_item_data)

            stripped.append(stripped_item)

        version = d.pop("version")

        publish_preview_out = cls(
            catalog=catalog,
            flow_id=flow_id,
            name=name,
            published=published,
            resources=resources,
            shape=shape,
            slug=slug,
            stripped=stripped,
            version=version,
        )

        publish_preview_out.additional_properties = d
        return publish_preview_out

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
