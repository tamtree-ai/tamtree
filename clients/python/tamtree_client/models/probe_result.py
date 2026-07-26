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
    """

    ok: bool
    capabilities: Union["ProbeResultCapabilitiesType0", None, Unset] = UNSET
    detail: Union[Unset, str] = ""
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

        probe_result = cls(
            ok=ok,
            capabilities=capabilities,
            detail=detail,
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
