from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.probe_result_keyword_type_0 import ProbeResultKeywordType0
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.probe_result_capabilities_type_0 import ProbeResultCapabilitiesType0


T = TypeVar("T", bound="ProbeResult")


@_attrs_define
class ProbeResult:
    """
    Attributes:
        ok (bool):
        authenticated (Union[None, Unset, bool]):
        capabilities (Union['ProbeResultCapabilitiesType0', None, Unset]):
        detail (Union[Unset, str]):  Default: ''.
        hybrid (Union[None, Unset, bool]):
        keyword (Union[None, ProbeResultKeywordType0, Unset]):
        max_dims (Union[None, Unset, int]):
        metrics (Union[None, Unset, list[str]]):
        reachable (Union[None, Unset, bool]):
        record_count_on_page (Union[None, Unset, int]): How many records the first page actually yielded.
        round_trip (Union[None, Unset, bool]): Created, wrote to, searched and removed a test collection.
        sample_records (Union[None, Unset, list[Any]]): Up to 5 records from the first page, size-capped. A trailing
            "...truncated" marker means the list was shortened.
        status (Union[None, Unset, int]): HTTP status of the probe request, when one was made.
        version (Union[None, Unset, str]):
    """

    ok: bool
    authenticated: Union[None, Unset, bool] = UNSET
    capabilities: Union["ProbeResultCapabilitiesType0", None, Unset] = UNSET
    detail: Union[Unset, str] = ""
    hybrid: Union[None, Unset, bool] = UNSET
    keyword: Union[None, ProbeResultKeywordType0, Unset] = UNSET
    max_dims: Union[None, Unset, int] = UNSET
    metrics: Union[None, Unset, list[str]] = UNSET
    reachable: Union[None, Unset, bool] = UNSET
    record_count_on_page: Union[None, Unset, int] = UNSET
    round_trip: Union[None, Unset, bool] = UNSET
    sample_records: Union[None, Unset, list[Any]] = UNSET
    status: Union[None, Unset, int] = UNSET
    version: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.probe_result_capabilities_type_0 import ProbeResultCapabilitiesType0

        ok = self.ok

        authenticated: Union[None, Unset, bool]
        if isinstance(self.authenticated, Unset):
            authenticated = UNSET
        else:
            authenticated = self.authenticated

        capabilities: Union[None, Unset, dict[str, Any]]
        if isinstance(self.capabilities, Unset):
            capabilities = UNSET
        elif isinstance(self.capabilities, ProbeResultCapabilitiesType0):
            capabilities = self.capabilities.to_dict()
        else:
            capabilities = self.capabilities

        detail = self.detail

        hybrid: Union[None, Unset, bool]
        if isinstance(self.hybrid, Unset):
            hybrid = UNSET
        else:
            hybrid = self.hybrid

        keyword: Union[None, Unset, str]
        if isinstance(self.keyword, Unset):
            keyword = UNSET
        elif isinstance(self.keyword, ProbeResultKeywordType0):
            keyword = self.keyword.value
        else:
            keyword = self.keyword

        max_dims: Union[None, Unset, int]
        if isinstance(self.max_dims, Unset):
            max_dims = UNSET
        else:
            max_dims = self.max_dims

        metrics: Union[None, Unset, list[str]]
        if isinstance(self.metrics, Unset):
            metrics = UNSET
        elif isinstance(self.metrics, list):
            metrics = self.metrics

        else:
            metrics = self.metrics

        reachable: Union[None, Unset, bool]
        if isinstance(self.reachable, Unset):
            reachable = UNSET
        else:
            reachable = self.reachable

        record_count_on_page: Union[None, Unset, int]
        if isinstance(self.record_count_on_page, Unset):
            record_count_on_page = UNSET
        else:
            record_count_on_page = self.record_count_on_page

        round_trip: Union[None, Unset, bool]
        if isinstance(self.round_trip, Unset):
            round_trip = UNSET
        else:
            round_trip = self.round_trip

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

        version: Union[None, Unset, str]
        if isinstance(self.version, Unset):
            version = UNSET
        else:
            version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ok": ok,
            }
        )
        if authenticated is not UNSET:
            field_dict["authenticated"] = authenticated
        if capabilities is not UNSET:
            field_dict["capabilities"] = capabilities
        if detail is not UNSET:
            field_dict["detail"] = detail
        if hybrid is not UNSET:
            field_dict["hybrid"] = hybrid
        if keyword is not UNSET:
            field_dict["keyword"] = keyword
        if max_dims is not UNSET:
            field_dict["max_dims"] = max_dims
        if metrics is not UNSET:
            field_dict["metrics"] = metrics
        if reachable is not UNSET:
            field_dict["reachable"] = reachable
        if record_count_on_page is not UNSET:
            field_dict["record_count_on_page"] = record_count_on_page
        if round_trip is not UNSET:
            field_dict["round_trip"] = round_trip
        if sample_records is not UNSET:
            field_dict["sample_records"] = sample_records
        if status is not UNSET:
            field_dict["status"] = status
        if version is not UNSET:
            field_dict["version"] = version

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.probe_result_capabilities_type_0 import ProbeResultCapabilitiesType0

        d = dict(src_dict)
        ok = d.pop("ok")

        def _parse_authenticated(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        authenticated = _parse_authenticated(d.pop("authenticated", UNSET))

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

        def _parse_hybrid(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        hybrid = _parse_hybrid(d.pop("hybrid", UNSET))

        def _parse_keyword(data: object) -> Union[None, ProbeResultKeywordType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                keyword_type_0 = ProbeResultKeywordType0(data)

                return keyword_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, ProbeResultKeywordType0, Unset], data)

        keyword = _parse_keyword(d.pop("keyword", UNSET))

        def _parse_max_dims(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        max_dims = _parse_max_dims(d.pop("max_dims", UNSET))

        def _parse_metrics(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                metrics_type_0 = cast(list[str], data)

                return metrics_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        metrics = _parse_metrics(d.pop("metrics", UNSET))

        def _parse_reachable(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        reachable = _parse_reachable(d.pop("reachable", UNSET))

        def _parse_record_count_on_page(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        record_count_on_page = _parse_record_count_on_page(d.pop("record_count_on_page", UNSET))

        def _parse_round_trip(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        round_trip = _parse_round_trip(d.pop("round_trip", UNSET))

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

        def _parse_version(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        version = _parse_version(d.pop("version", UNSET))

        probe_result = cls(
            ok=ok,
            authenticated=authenticated,
            capabilities=capabilities,
            detail=detail,
            hybrid=hybrid,
            keyword=keyword,
            max_dims=max_dims,
            metrics=metrics,
            reachable=reachable,
            record_count_on_page=record_count_on_page,
            round_trip=round_trip,
            sample_records=sample_records,
            status=status,
            version=version,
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
