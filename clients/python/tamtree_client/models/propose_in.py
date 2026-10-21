from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.propose_in_input_sample_type_0_item import ProposeInInputSampleType0Item
    from ..models.propose_in_params import ProposeInParams


T = TypeVar("T", bound="ProposeIn")


@_attrs_define
class ProposeIn:
    """
    Attributes:
        target_output (Any):
        current_output (Union[Unset, Any]):
        input_sample (Union[None, Unset, list['ProposeInInputSampleType0Item']]):
        instruction (Union[Unset, str]):  Default: ''.
        model_profile (Union[None, Unset, str]):
        params (Union[Unset, ProposeInParams]):
    """

    target_output: Any
    current_output: Union[Unset, Any] = UNSET
    input_sample: Union[None, Unset, list["ProposeInInputSampleType0Item"]] = UNSET
    instruction: Union[Unset, str] = ""
    model_profile: Union[None, Unset, str] = UNSET
    params: Union[Unset, "ProposeInParams"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        target_output = self.target_output

        current_output = self.current_output

        input_sample: Union[None, Unset, list[dict[str, Any]]]
        if isinstance(self.input_sample, Unset):
            input_sample = UNSET
        elif isinstance(self.input_sample, list):
            input_sample = []
            for input_sample_type_0_item_data in self.input_sample:
                input_sample_type_0_item = input_sample_type_0_item_data.to_dict()
                input_sample.append(input_sample_type_0_item)

        else:
            input_sample = self.input_sample

        instruction = self.instruction

        model_profile: Union[None, Unset, str]
        if isinstance(self.model_profile, Unset):
            model_profile = UNSET
        else:
            model_profile = self.model_profile

        params: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.params, Unset):
            params = self.params.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "target_output": target_output,
            }
        )
        if current_output is not UNSET:
            field_dict["current_output"] = current_output
        if input_sample is not UNSET:
            field_dict["input_sample"] = input_sample
        if instruction is not UNSET:
            field_dict["instruction"] = instruction
        if model_profile is not UNSET:
            field_dict["model_profile"] = model_profile
        if params is not UNSET:
            field_dict["params"] = params

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.propose_in_input_sample_type_0_item import ProposeInInputSampleType0Item
        from ..models.propose_in_params import ProposeInParams

        d = dict(src_dict)
        target_output = d.pop("target_output")

        current_output = d.pop("current_output", UNSET)

        def _parse_input_sample(data: object) -> Union[None, Unset, list["ProposeInInputSampleType0Item"]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                input_sample_type_0 = []
                _input_sample_type_0 = data
                for input_sample_type_0_item_data in _input_sample_type_0:
                    input_sample_type_0_item = ProposeInInputSampleType0Item.from_dict(input_sample_type_0_item_data)

                    input_sample_type_0.append(input_sample_type_0_item)

                return input_sample_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["ProposeInInputSampleType0Item"]], data)

        input_sample = _parse_input_sample(d.pop("input_sample", UNSET))

        instruction = d.pop("instruction", UNSET)

        def _parse_model_profile(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile = _parse_model_profile(d.pop("model_profile", UNSET))

        _params = d.pop("params", UNSET)
        params: Union[Unset, ProposeInParams]
        if isinstance(_params, Unset):
            params = UNSET
        else:
            params = ProposeInParams.from_dict(_params)

        propose_in = cls(
            target_output=target_output,
            current_output=current_output,
            input_sample=input_sample,
            instruction=instruction,
            model_profile=model_profile,
            params=params,
        )

        propose_in.additional_properties = d
        return propose_in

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
