from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.code_gen_out_usage import CodeGenOutUsage


T = TypeVar("T", bound="CodeGenOut")


@_attrs_define
class CodeGenOut:
    """
    Attributes:
        code (str):
        summary (str):
        model_profile_id (Union[None, Unset, str]):
        usage (Union[Unset, CodeGenOutUsage]):
    """

    code: str
    summary: str
    model_profile_id: Union[None, Unset, str] = UNSET
    usage: Union[Unset, "CodeGenOutUsage"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        code = self.code

        summary = self.summary

        model_profile_id: Union[None, Unset, str]
        if isinstance(self.model_profile_id, Unset):
            model_profile_id = UNSET
        else:
            model_profile_id = self.model_profile_id

        usage: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.usage, Unset):
            usage = self.usage.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "code": code,
                "summary": summary,
            }
        )
        if model_profile_id is not UNSET:
            field_dict["model_profile_id"] = model_profile_id
        if usage is not UNSET:
            field_dict["usage"] = usage

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.code_gen_out_usage import CodeGenOutUsage

        d = dict(src_dict)
        code = d.pop("code")

        summary = d.pop("summary")

        def _parse_model_profile_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile_id = _parse_model_profile_id(d.pop("model_profile_id", UNSET))

        _usage = d.pop("usage", UNSET)
        usage: Union[Unset, CodeGenOutUsage]
        if isinstance(_usage, Unset):
            usage = UNSET
        else:
            usage = CodeGenOutUsage.from_dict(_usage)

        code_gen_out = cls(
            code=code,
            summary=summary,
            model_profile_id=model_profile_id,
            usage=usage,
        )

        code_gen_out.additional_properties = d
        return code_gen_out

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
