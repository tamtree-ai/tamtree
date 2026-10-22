from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.step_test_in_mode import StepTestInMode
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.step_test_in_definition_type_0 import StepTestInDefinitionType0
    from ..models.step_test_in_inputs_type_0 import StepTestInInputsType0
    from ..models.step_test_source import StepTestSource


T = TypeVar("T", bound="StepTestIn")


@_attrs_define
class StepTestIn:
    """
    Attributes:
        definition (Union['StepTestInDefinitionType0', None, Unset]):
        inputs (Union['StepTestInInputsType0', None, Unset]):
        item (Union[None, Unset, int]):
        live (Union[Unset, list[str]]):
        mode (Union[Unset, StepTestInMode]):  Default: StepTestInMode.DRY_RUN.
        source (Union['StepTestSource', None, Unset]):
    """

    definition: Union["StepTestInDefinitionType0", None, Unset] = UNSET
    inputs: Union["StepTestInInputsType0", None, Unset] = UNSET
    item: Union[None, Unset, int] = UNSET
    live: Union[Unset, list[str]] = UNSET
    mode: Union[Unset, StepTestInMode] = StepTestInMode.DRY_RUN
    source: Union["StepTestSource", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.step_test_in_definition_type_0 import StepTestInDefinitionType0
        from ..models.step_test_in_inputs_type_0 import StepTestInInputsType0
        from ..models.step_test_source import StepTestSource

        definition: Union[None, Unset, dict[str, Any]]
        if isinstance(self.definition, Unset):
            definition = UNSET
        elif isinstance(self.definition, StepTestInDefinitionType0):
            definition = self.definition.to_dict()
        else:
            definition = self.definition

        inputs: Union[None, Unset, dict[str, Any]]
        if isinstance(self.inputs, Unset):
            inputs = UNSET
        elif isinstance(self.inputs, StepTestInInputsType0):
            inputs = self.inputs.to_dict()
        else:
            inputs = self.inputs

        item: Union[None, Unset, int]
        if isinstance(self.item, Unset):
            item = UNSET
        else:
            item = self.item

        live: Union[Unset, list[str]] = UNSET
        if not isinstance(self.live, Unset):
            live = self.live

        mode: Union[Unset, str] = UNSET
        if not isinstance(self.mode, Unset):
            mode = self.mode.value

        source: Union[None, Unset, dict[str, Any]]
        if isinstance(self.source, Unset):
            source = UNSET
        elif isinstance(self.source, StepTestSource):
            source = self.source.to_dict()
        else:
            source = self.source

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if definition is not UNSET:
            field_dict["definition"] = definition
        if inputs is not UNSET:
            field_dict["inputs"] = inputs
        if item is not UNSET:
            field_dict["item"] = item
        if live is not UNSET:
            field_dict["live"] = live
        if mode is not UNSET:
            field_dict["mode"] = mode
        if source is not UNSET:
            field_dict["source"] = source

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.step_test_in_definition_type_0 import StepTestInDefinitionType0
        from ..models.step_test_in_inputs_type_0 import StepTestInInputsType0
        from ..models.step_test_source import StepTestSource

        d = dict(src_dict)

        def _parse_definition(data: object) -> Union["StepTestInDefinitionType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                definition_type_0 = StepTestInDefinitionType0.from_dict(data)

                return definition_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StepTestInDefinitionType0", None, Unset], data)

        definition = _parse_definition(d.pop("definition", UNSET))

        def _parse_inputs(data: object) -> Union["StepTestInInputsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                inputs_type_0 = StepTestInInputsType0.from_dict(data)

                return inputs_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StepTestInInputsType0", None, Unset], data)

        inputs = _parse_inputs(d.pop("inputs", UNSET))

        def _parse_item(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        item = _parse_item(d.pop("item", UNSET))

        live = cast(list[str], d.pop("live", UNSET))

        _mode = d.pop("mode", UNSET)
        mode: Union[Unset, StepTestInMode]
        if isinstance(_mode, Unset):
            mode = UNSET
        else:
            mode = StepTestInMode(_mode)

        def _parse_source(data: object) -> Union["StepTestSource", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                source_type_0 = StepTestSource.from_dict(data)

                return source_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StepTestSource", None, Unset], data)

        source = _parse_source(d.pop("source", UNSET))

        step_test_in = cls(
            definition=definition,
            inputs=inputs,
            item=item,
            live=live,
            mode=mode,
            source=source,
        )

        step_test_in.additional_properties = d
        return step_test_in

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
