from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.publish_request_catalog_type_0 import PublishRequestCatalogType0


T = TypeVar("T", bound="PublishRequest")


@_attrs_define
class PublishRequest:
    """`03` §5: publish a flow and its dependency closure into this
    workspace's catalog tier. `catalog` is the modal's edited metadata (B2);
    omitted entirely, the server derives the whole block.

        Attributes:
            flow_id (str):
            catalog (Union['PublishRequestCatalogType0', None, Unset]):
    """

    flow_id: str
    catalog: Union["PublishRequestCatalogType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.publish_request_catalog_type_0 import PublishRequestCatalogType0

        flow_id = self.flow_id

        catalog: Union[None, Unset, dict[str, Any]]
        if isinstance(self.catalog, Unset):
            catalog = UNSET
        elif isinstance(self.catalog, PublishRequestCatalogType0):
            catalog = self.catalog.to_dict()
        else:
            catalog = self.catalog

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "flow_id": flow_id,
            }
        )
        if catalog is not UNSET:
            field_dict["catalog"] = catalog

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.publish_request_catalog_type_0 import PublishRequestCatalogType0

        d = dict(src_dict)
        flow_id = d.pop("flow_id")

        def _parse_catalog(data: object) -> Union["PublishRequestCatalogType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                catalog_type_0 = PublishRequestCatalogType0.from_dict(data)

                return catalog_type_0
            except:  # noqa: E722
                pass
            return cast(Union["PublishRequestCatalogType0", None, Unset], data)

        catalog = _parse_catalog(d.pop("catalog", UNSET))

        publish_request = cls(
            flow_id=flow_id,
            catalog=catalog,
        )

        publish_request.additional_properties = d
        return publish_request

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
