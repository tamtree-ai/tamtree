from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.function_description_out_input_schema_type_0 import FunctionDescriptionOutInputSchemaType0
    from ..models.function_description_out_output_schema_type_0 import FunctionDescriptionOutOutputSchemaType0


T = TypeVar("T", bound="FunctionDescriptionOut")


@_attrs_define
class FunctionDescriptionOut:
    """C3: the function's own answer to `describe`. Like `FunctionOptions`, a
    function that can't answer is a sentence in `error`, not a 4xx: the panel
    says it and the hand-typed shapes stay as they are.

        Attributes:
            error (Union[None, Unset, str]):
            input_schema (Union['FunctionDescriptionOutInputSchemaType0', None, Unset]):
            output_schema (Union['FunctionDescriptionOutOutputSchemaType0', None, Unset]):
    """

    error: Union[None, Unset, str] = UNSET
    input_schema: Union["FunctionDescriptionOutInputSchemaType0", None, Unset] = UNSET
    output_schema: Union["FunctionDescriptionOutOutputSchemaType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.function_description_out_input_schema_type_0 import FunctionDescriptionOutInputSchemaType0
        from ..models.function_description_out_output_schema_type_0 import FunctionDescriptionOutOutputSchemaType0

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        input_schema: Union[None, Unset, dict[str, Any]]
        if isinstance(self.input_schema, Unset):
            input_schema = UNSET
        elif isinstance(self.input_schema, FunctionDescriptionOutInputSchemaType0):
            input_schema = self.input_schema.to_dict()
        else:
            input_schema = self.input_schema

        output_schema: Union[None, Unset, dict[str, Any]]
        if isinstance(self.output_schema, Unset):
            output_schema = UNSET
        elif isinstance(self.output_schema, FunctionDescriptionOutOutputSchemaType0):
            output_schema = self.output_schema.to_dict()
        else:
            output_schema = self.output_schema

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if error is not UNSET:
            field_dict["error"] = error
        if input_schema is not UNSET:
            field_dict["input_schema"] = input_schema
        if output_schema is not UNSET:
            field_dict["output_schema"] = output_schema

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.function_description_out_input_schema_type_0 import FunctionDescriptionOutInputSchemaType0
        from ..models.function_description_out_output_schema_type_0 import FunctionDescriptionOutOutputSchemaType0

        d = dict(src_dict)

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_input_schema(data: object) -> Union["FunctionDescriptionOutInputSchemaType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                input_schema_type_0 = FunctionDescriptionOutInputSchemaType0.from_dict(data)

                return input_schema_type_0
            except:  # noqa: E722
                pass
            return cast(Union["FunctionDescriptionOutInputSchemaType0", None, Unset], data)

        input_schema = _parse_input_schema(d.pop("input_schema", UNSET))

        def _parse_output_schema(data: object) -> Union["FunctionDescriptionOutOutputSchemaType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                output_schema_type_0 = FunctionDescriptionOutOutputSchemaType0.from_dict(data)

                return output_schema_type_0
            except:  # noqa: E722
                pass
            return cast(Union["FunctionDescriptionOutOutputSchemaType0", None, Unset], data)

        output_schema = _parse_output_schema(d.pop("output_schema", UNSET))

        function_description_out = cls(
            error=error,
            input_schema=input_schema,
            output_schema=output_schema,
        )

        function_description_out.additional_properties = d
        return function_description_out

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
