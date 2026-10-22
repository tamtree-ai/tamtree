from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.propose_out_params import ProposeOutParams
    from ..models.propose_out_usage import ProposeOutUsage


T = TypeVar("T", bound="ProposeOut")


@_attrs_define
class ProposeOut:
    """
    Attributes:
        params (ProposeOutParams):
        summary (Union[Unset, str]):  Default: ''.
        usage (Union[Unset, ProposeOutUsage]):
    """

    params: "ProposeOutParams"
    summary: Union[Unset, str] = ""
    usage: Union[Unset, "ProposeOutUsage"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        params = self.params.to_dict()

        summary = self.summary

        usage: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.usage, Unset):
            usage = self.usage.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "params": params,
            }
        )
        if summary is not UNSET:
            field_dict["summary"] = summary
        if usage is not UNSET:
            field_dict["usage"] = usage

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.propose_out_params import ProposeOutParams
        from ..models.propose_out_usage import ProposeOutUsage

        d = dict(src_dict)
        params = ProposeOutParams.from_dict(d.pop("params"))

        summary = d.pop("summary", UNSET)

        _usage = d.pop("usage", UNSET)
        usage: Union[Unset, ProposeOutUsage]
        if isinstance(_usage, Unset):
            usage = UNSET
        else:
            usage = ProposeOutUsage.from_dict(_usage)

        propose_out = cls(
            params=params,
            summary=summary,
            usage=usage,
        )

        propose_out.additional_properties = d
        return propose_out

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
