from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.credential_requirement_display_options_type_0 import CredentialRequirementDisplayOptionsType0


T = TypeVar("T", bound="CredentialRequirement")


@_attrs_define
class CredentialRequirement:
    """
    Attributes:
        type_ (str):
        display_options (Union['CredentialRequirementDisplayOptionsType0', None, Unset]):
        label (Union[Unset, str]):  Default: ''.
        required (Union[Unset, bool]):  Default: True.
    """

    type_: str
    display_options: Union["CredentialRequirementDisplayOptionsType0", None, Unset] = UNSET
    label: Union[Unset, str] = ""
    required: Union[Unset, bool] = True

    def to_dict(self) -> dict[str, Any]:
        from ..models.credential_requirement_display_options_type_0 import CredentialRequirementDisplayOptionsType0

        type_ = self.type_

        display_options: Union[None, Unset, dict[str, Any]]
        if isinstance(self.display_options, Unset):
            display_options = UNSET
        elif isinstance(self.display_options, CredentialRequirementDisplayOptionsType0):
            display_options = self.display_options.to_dict()
        else:
            display_options = self.display_options

        label = self.label

        required = self.required

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "type": type_,
            }
        )
        if display_options is not UNSET:
            field_dict["display_options"] = display_options
        if label is not UNSET:
            field_dict["label"] = label
        if required is not UNSET:
            field_dict["required"] = required

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.credential_requirement_display_options_type_0 import CredentialRequirementDisplayOptionsType0

        d = dict(src_dict)
        type_ = d.pop("type")

        def _parse_display_options(data: object) -> Union["CredentialRequirementDisplayOptionsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                display_options_type_0 = CredentialRequirementDisplayOptionsType0.from_dict(data)

                return display_options_type_0
            except:  # noqa: E722
                pass
            return cast(Union["CredentialRequirementDisplayOptionsType0", None, Unset], data)

        display_options = _parse_display_options(d.pop("display_options", UNSET))

        label = d.pop("label", UNSET)

        required = d.pop("required", UNSET)

        credential_requirement = cls(
            type_=type_,
            display_options=display_options,
            label=label,
            required=required,
        )

        return credential_requirement
