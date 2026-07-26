from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.probe_request_config import ProbeRequestConfig
    from ..models.probe_request_item_type_0 import ProbeRequestItemType0


T = TypeVar("T", bound="ProbeRequest")


@_attrs_define
class ProbeRequest:
    """
    Attributes:
        config (Union[Unset, ProbeRequestConfig]):
        credential_id (Union[None, Unset, str]):
        item (Union['ProbeRequestItemType0', None, Unset]): A sample input item for a declarative node whose operation
            is `per_item` and references `{item.*}` (H6). Without one such an operation cannot be rendered, and the probe
            says so rather than substituting an empty value.
    """

    config: Union[Unset, "ProbeRequestConfig"] = UNSET
    credential_id: Union[None, Unset, str] = UNSET
    item: Union["ProbeRequestItemType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.probe_request_item_type_0 import ProbeRequestItemType0

        config: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        credential_id: Union[None, Unset, str]
        if isinstance(self.credential_id, Unset):
            credential_id = UNSET
        else:
            credential_id = self.credential_id

        item: Union[None, Unset, dict[str, Any]]
        if isinstance(self.item, Unset):
            item = UNSET
        elif isinstance(self.item, ProbeRequestItemType0):
            item = self.item.to_dict()
        else:
            item = self.item

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if config is not UNSET:
            field_dict["config"] = config
        if credential_id is not UNSET:
            field_dict["credential_id"] = credential_id
        if item is not UNSET:
            field_dict["item"] = item

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.probe_request_config import ProbeRequestConfig
        from ..models.probe_request_item_type_0 import ProbeRequestItemType0

        d = dict(src_dict)
        _config = d.pop("config", UNSET)
        config: Union[Unset, ProbeRequestConfig]
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = ProbeRequestConfig.from_dict(_config)

        def _parse_credential_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        credential_id = _parse_credential_id(d.pop("credential_id", UNSET))

        def _parse_item(data: object) -> Union["ProbeRequestItemType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                item_type_0 = ProbeRequestItemType0.from_dict(data)

                return item_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ProbeRequestItemType0", None, Unset], data)

        item = _parse_item(d.pop("item", UNSET))

        probe_request = cls(
            config=config,
            credential_id=credential_id,
            item=item,
        )

        probe_request.additional_properties = d
        return probe_request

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
