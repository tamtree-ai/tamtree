from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.probe_result_capabilities_type_0 import ProbeResultCapabilitiesType0


T = TypeVar("T", bound="ProbeResult")


@_attrs_define
class ProbeResult:
    """
    Attributes:
        ok (bool):
        capabilities (Union['ProbeResultCapabilitiesType0', None, Unset]):
        detail (Union[Unset, str]):  Default: ''.
        record_count_on_page (Union[None, Unset, int]): How many records the first page actually yielded.
        sample_records (Union[None, Unset, list[Any]]): Up to 5 records from the first page, size-capped. A trailing
            "...truncated" marker means the list was shortened.
        status (Union[None, Unset, int]): HTTP status of the probe request, when one was made.
    """

    ok: bool
    capabilities: Union["ProbeResultCapabilitiesType0", None, Unset] = UNSET
    detail: Union[Unset, str] = ""
    record_count_on_page: Union[None, Unset, int] = UNSET
    sample_records: Union[None, Unset, list[Any]] = UNSET
    status: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.probe_result_capabilities_type_0 import ProbeResultCapabilitiesType0

        ok = self.ok

        capabilities: Union[None, Unset, dict[str, Any]]
        if isinstance(self.capabilities, Unset):
            capabilities = UNSET
        elif isinstance(self.capabilities, ProbeResultCapabilitiesType0):
            capabilities = self.capabilities.to_dict()
        else:
            capabilities = self.capabilities

        detail = self.detail

        record_count_on_page: Union[None, Unset, int]
        if isinstance(self.record_count_on_page, Unset):
            record_count_on_page = UNSET
        else:
            record_count_on_page = self.record_count_on_page

        sample_records: Union[None, Unset, list[Any]]
        if isinstance(self.sample_records, Unset):
            sample_records = UNSET
        elif isinstance(self.sample_records, list):
            sample_records = self.sample_records

        else:
            sample_records = self.sample_records

        status: Union[None, Unset, int]
        if isinstance(self.status, Unset):
            status = UNSET
        else:
            status = self.status

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ok": ok,
            }
        )
        if capabilities is not UNSET:
            field_dict["capabilities"] = capabilities
        if detail is not UNSET:
            field_dict["detail"] = detail
        if record_count_on_page is not UNSET:
            field_dict["record_count_on_page"] = record_count_on_page
        if sample_records is not UNSET:
            field_dict["sample_records"] = sample_records
        if status is not UNSET:
            field_dict["status"] = status

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.probe_result_capabilities_type_0 import ProbeResultCapabilitiesType0

        d = dict(src_dict)
        ok = d.pop("ok")

        def _parse_capabilities(data: object) -> Union["ProbeResultCapabilitiesType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                capabilities_type_0 = ProbeResultCapabilitiesType0.from_dict(data)

                return capabilities_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ProbeResultCapabilitiesType0", None, Unset], data)

        capabilities = _parse_capabilities(d.pop("capabilities", UNSET))

        detail = d.pop("detail", UNSET)

        def _parse_record_count_on_page(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        record_count_on_page = _parse_record_count_on_page(d.pop("record_count_on_page", UNSET))

        def _parse_sample_records(data: object) -> Union[None, Unset, list[Any]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                sample_records_type_0 = cast(list[Any], data)

                return sample_records_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[Any]], data)

        sample_records = _parse_sample_records(d.pop("sample_records", UNSET))

        def _parse_status(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        status = _parse_status(d.pop("status", UNSET))

        probe_result = cls(
            ok=ok,
            capabilities=capabilities,
            detail=detail,
            record_count_on_page=record_count_on_page,
            sample_records=sample_records,
            status=status,
        )

        probe_result.additional_properties = d
        return probe_result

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
