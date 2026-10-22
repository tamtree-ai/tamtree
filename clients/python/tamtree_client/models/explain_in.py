from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.explain_in_input_sample_type_0_item import ExplainInInputSampleType0Item
    from ..models.explain_in_params import ExplainInParams
    from ..models.explain_in_sent_type_0 import ExplainInSentType0


T = TypeVar("T", bound="ExplainIn")


@_attrs_define
class ExplainIn:
    """
    Attributes:
        error (Union[None, Unset, str]):
        input_sample (Union[None, Unset, list['ExplainInInputSampleType0Item']]):
        model_profile (Union[None, Unset, str]):
        output (Union[Unset, Any]):
        params (Union[Unset, ExplainInParams]):
        sent (Union['ExplainInSentType0', None, Unset]):
    """

    error: Union[None, Unset, str] = UNSET
    input_sample: Union[None, Unset, list["ExplainInInputSampleType0Item"]] = UNSET
    model_profile: Union[None, Unset, str] = UNSET
    output: Union[Unset, Any] = UNSET
    params: Union[Unset, "ExplainInParams"] = UNSET
    sent: Union["ExplainInSentType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.explain_in_sent_type_0 import ExplainInSentType0

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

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

        model_profile: Union[None, Unset, str]
        if isinstance(self.model_profile, Unset):
            model_profile = UNSET
        else:
            model_profile = self.model_profile

        output = self.output

        params: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.params, Unset):
            params = self.params.to_dict()

        sent: Union[None, Unset, dict[str, Any]]
        if isinstance(self.sent, Unset):
            sent = UNSET
        elif isinstance(self.sent, ExplainInSentType0):
            sent = self.sent.to_dict()
        else:
            sent = self.sent

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if error is not UNSET:
            field_dict["error"] = error
        if input_sample is not UNSET:
            field_dict["input_sample"] = input_sample
        if model_profile is not UNSET:
            field_dict["model_profile"] = model_profile
        if output is not UNSET:
            field_dict["output"] = output
        if params is not UNSET:
            field_dict["params"] = params
        if sent is not UNSET:
            field_dict["sent"] = sent

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.explain_in_input_sample_type_0_item import ExplainInInputSampleType0Item
        from ..models.explain_in_params import ExplainInParams
        from ..models.explain_in_sent_type_0 import ExplainInSentType0

        d = dict(src_dict)

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_input_sample(data: object) -> Union[None, Unset, list["ExplainInInputSampleType0Item"]]:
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
                    input_sample_type_0_item = ExplainInInputSampleType0Item.from_dict(input_sample_type_0_item_data)

                    input_sample_type_0.append(input_sample_type_0_item)

                return input_sample_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["ExplainInInputSampleType0Item"]], data)

        input_sample = _parse_input_sample(d.pop("input_sample", UNSET))

        def _parse_model_profile(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile = _parse_model_profile(d.pop("model_profile", UNSET))

        output = d.pop("output", UNSET)

        _params = d.pop("params", UNSET)
        params: Union[Unset, ExplainInParams]
        if isinstance(_params, Unset):
            params = UNSET
        else:
            params = ExplainInParams.from_dict(_params)

        def _parse_sent(data: object) -> Union["ExplainInSentType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                sent_type_0 = ExplainInSentType0.from_dict(data)

                return sent_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ExplainInSentType0", None, Unset], data)

        sent = _parse_sent(d.pop("sent", UNSET))

        explain_in = cls(
            error=error,
            input_sample=input_sample,
            model_profile=model_profile,
            output=output,
            params=params,
            sent=sent,
        )

        explain_in.additional_properties = d
        return explain_in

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
