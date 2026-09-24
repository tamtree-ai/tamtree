from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.code_test_in_input_data_item import CodeTestInInputDataItem
    from ..models.code_test_in_sample_items_type_0_item import CodeTestInSampleItemsType0Item


T = TypeVar("T", bound="CodeTestIn")


@_attrs_define
class CodeTestIn:
    """
    Attributes:
        code (str):
        allow_network (Union[Unset, bool]):  Default: False.
        input_data (Union[Unset, list['CodeTestInInputDataItem']]):
        language (Union[Unset, str]):  Default: 'python'.
        network (Union[None, Unset, str]):
        network_hosts (Union[Unset, list[Any]]):
        run_id (Union[None, Unset, str]):
        sample_items (Union[None, Unset, list['CodeTestInSampleItemsType0Item']]):
        timeout_s (Union[Unset, int]):  Default: 30.
    """

    code: str
    allow_network: Union[Unset, bool] = False
    input_data: Union[Unset, list["CodeTestInInputDataItem"]] = UNSET
    language: Union[Unset, str] = "python"
    network: Union[None, Unset, str] = UNSET
    network_hosts: Union[Unset, list[Any]] = UNSET
    run_id: Union[None, Unset, str] = UNSET
    sample_items: Union[None, Unset, list["CodeTestInSampleItemsType0Item"]] = UNSET
    timeout_s: Union[Unset, int] = 30
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        code = self.code

        allow_network = self.allow_network

        input_data: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.input_data, Unset):
            input_data = []
            for input_data_item_data in self.input_data:
                input_data_item = input_data_item_data.to_dict()
                input_data.append(input_data_item)

        language = self.language

        network: Union[None, Unset, str]
        if isinstance(self.network, Unset):
            network = UNSET
        else:
            network = self.network

        network_hosts: Union[Unset, list[Any]] = UNSET
        if not isinstance(self.network_hosts, Unset):
            network_hosts = self.network_hosts

        run_id: Union[None, Unset, str]
        if isinstance(self.run_id, Unset):
            run_id = UNSET
        else:
            run_id = self.run_id

        sample_items: Union[None, Unset, list[dict[str, Any]]]
        if isinstance(self.sample_items, Unset):
            sample_items = UNSET
        elif isinstance(self.sample_items, list):
            sample_items = []
            for sample_items_type_0_item_data in self.sample_items:
                sample_items_type_0_item = sample_items_type_0_item_data.to_dict()
                sample_items.append(sample_items_type_0_item)

        else:
            sample_items = self.sample_items

        timeout_s = self.timeout_s

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "code": code,
            }
        )
        if allow_network is not UNSET:
            field_dict["allow_network"] = allow_network
        if input_data is not UNSET:
            field_dict["input_data"] = input_data
        if language is not UNSET:
            field_dict["language"] = language
        if network is not UNSET:
            field_dict["network"] = network
        if network_hosts is not UNSET:
            field_dict["network_hosts"] = network_hosts
        if run_id is not UNSET:
            field_dict["run_id"] = run_id
        if sample_items is not UNSET:
            field_dict["sample_items"] = sample_items
        if timeout_s is not UNSET:
            field_dict["timeout_s"] = timeout_s

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.code_test_in_input_data_item import CodeTestInInputDataItem
        from ..models.code_test_in_sample_items_type_0_item import CodeTestInSampleItemsType0Item

        d = dict(src_dict)
        code = d.pop("code")

        allow_network = d.pop("allow_network", UNSET)

        input_data = []
        _input_data = d.pop("input_data", UNSET)
        for input_data_item_data in _input_data or []:
            input_data_item = CodeTestInInputDataItem.from_dict(input_data_item_data)

            input_data.append(input_data_item)

        language = d.pop("language", UNSET)

        def _parse_network(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        network = _parse_network(d.pop("network", UNSET))

        network_hosts = cast(list[Any], d.pop("network_hosts", UNSET))

        def _parse_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        run_id = _parse_run_id(d.pop("run_id", UNSET))

        def _parse_sample_items(data: object) -> Union[None, Unset, list["CodeTestInSampleItemsType0Item"]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                sample_items_type_0 = []
                _sample_items_type_0 = data
                for sample_items_type_0_item_data in _sample_items_type_0:
                    sample_items_type_0_item = CodeTestInSampleItemsType0Item.from_dict(sample_items_type_0_item_data)

                    sample_items_type_0.append(sample_items_type_0_item)

                return sample_items_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["CodeTestInSampleItemsType0Item"]], data)

        sample_items = _parse_sample_items(d.pop("sample_items", UNSET))

        timeout_s = d.pop("timeout_s", UNSET)

        code_test_in = cls(
            code=code,
            allow_network=allow_network,
            input_data=input_data,
            language=language,
            network=network,
            network_hosts=network_hosts,
            run_id=run_id,
            sample_items=sample_items,
            timeout_s=timeout_s,
        )

        code_test_in.additional_properties = d
        return code_test_in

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
