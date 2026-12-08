from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.param_field_type import ParamFieldType
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.load_options_spec import LoadOptionsSpec
    from ..models.param_field_display_options_type_0 import ParamFieldDisplayOptionsType0
    from ..models.param_option import ParamOption


T = TypeVar("T", bound="ParamField")


@_attrs_define
class ParamField:
    """
    Attributes:
        label (str):
        name (str):
        type_ (ParamFieldType):
        default (Union[Unset, Any]):
        description (Union[None, Unset, str]):
        display_options (Union['ParamFieldDisplayOptionsType0', None, Unset]):
        literal_only (Union[Unset, bool]):  Default: False.
        load_options (Union['LoadOptionsSpec', None, Unset]):
        load_options_method (Union[None, Unset, str]):
        max_value (Union[None, Unset, float]):
        options (Union[None, Unset, list['ParamOption']]):
        required (Union[Unset, bool]):  Default: False.
    """

    label: str
    name: str
    type_: ParamFieldType
    default: Union[Unset, Any] = UNSET
    description: Union[None, Unset, str] = UNSET
    display_options: Union["ParamFieldDisplayOptionsType0", None, Unset] = UNSET
    literal_only: Union[Unset, bool] = False
    load_options: Union["LoadOptionsSpec", None, Unset] = UNSET
    load_options_method: Union[None, Unset, str] = UNSET
    max_value: Union[None, Unset, float] = UNSET
    options: Union[None, Unset, list["ParamOption"]] = UNSET
    required: Union[Unset, bool] = False

    def to_dict(self) -> dict[str, Any]:
        from ..models.load_options_spec import LoadOptionsSpec
        from ..models.param_field_display_options_type_0 import ParamFieldDisplayOptionsType0

        label = self.label

        name = self.name

        type_ = self.type_.value

        default = self.default

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        display_options: Union[None, Unset, dict[str, Any]]
        if isinstance(self.display_options, Unset):
            display_options = UNSET
        elif isinstance(self.display_options, ParamFieldDisplayOptionsType0):
            display_options = self.display_options.to_dict()
        else:
            display_options = self.display_options

        literal_only = self.literal_only

        load_options: Union[None, Unset, dict[str, Any]]
        if isinstance(self.load_options, Unset):
            load_options = UNSET
        elif isinstance(self.load_options, LoadOptionsSpec):
            load_options = self.load_options.to_dict()
        else:
            load_options = self.load_options

        load_options_method: Union[None, Unset, str]
        if isinstance(self.load_options_method, Unset):
            load_options_method = UNSET
        else:
            load_options_method = self.load_options_method

        max_value: Union[None, Unset, float]
        if isinstance(self.max_value, Unset):
            max_value = UNSET
        else:
            max_value = self.max_value

        options: Union[None, Unset, list[dict[str, Any]]]
        if isinstance(self.options, Unset):
            options = UNSET
        elif isinstance(self.options, list):
            options = []
            for options_type_0_item_data in self.options:
                options_type_0_item = options_type_0_item_data.to_dict()
                options.append(options_type_0_item)

        else:
            options = self.options

        required = self.required

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "label": label,
                "name": name,
                "type": type_,
            }
        )
        if default is not UNSET:
            field_dict["default"] = default
        if description is not UNSET:
            field_dict["description"] = description
        if display_options is not UNSET:
            field_dict["display_options"] = display_options
        if literal_only is not UNSET:
            field_dict["literal_only"] = literal_only
        if load_options is not UNSET:
            field_dict["load_options"] = load_options
        if load_options_method is not UNSET:
            field_dict["load_options_method"] = load_options_method
        if max_value is not UNSET:
            field_dict["max_value"] = max_value
        if options is not UNSET:
            field_dict["options"] = options
        if required is not UNSET:
            field_dict["required"] = required

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.load_options_spec import LoadOptionsSpec
        from ..models.param_field_display_options_type_0 import ParamFieldDisplayOptionsType0
        from ..models.param_option import ParamOption

        d = dict(src_dict)
        label = d.pop("label")

        name = d.pop("name")

        type_ = ParamFieldType(d.pop("type"))

        default = d.pop("default", UNSET)

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_display_options(data: object) -> Union["ParamFieldDisplayOptionsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                display_options_type_0 = ParamFieldDisplayOptionsType0.from_dict(data)

                return display_options_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ParamFieldDisplayOptionsType0", None, Unset], data)

        display_options = _parse_display_options(d.pop("display_options", UNSET))

        literal_only = d.pop("literal_only", UNSET)

        def _parse_load_options(data: object) -> Union["LoadOptionsSpec", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                load_options_type_0 = LoadOptionsSpec.from_dict(data)

                return load_options_type_0
            except:  # noqa: E722
                pass
            return cast(Union["LoadOptionsSpec", None, Unset], data)

        load_options = _parse_load_options(d.pop("load_options", UNSET))

        def _parse_load_options_method(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        load_options_method = _parse_load_options_method(d.pop("load_options_method", UNSET))

        def _parse_max_value(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        max_value = _parse_max_value(d.pop("max_value", UNSET))

        def _parse_options(data: object) -> Union[None, Unset, list["ParamOption"]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                options_type_0 = []
                _options_type_0 = data
                for options_type_0_item_data in _options_type_0:
                    options_type_0_item = ParamOption.from_dict(options_type_0_item_data)

                    options_type_0.append(options_type_0_item)

                return options_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["ParamOption"]], data)

        options = _parse_options(d.pop("options", UNSET))

        required = d.pop("required", UNSET)

        param_field = cls(
            label=label,
            name=name,
            type_=type_,
            default=default,
            description=description,
            display_options=display_options,
            literal_only=literal_only,
            load_options=load_options,
            load_options_method=load_options_method,
            max_value=max_value,
            options=options,
            required=required,
        )

        return param_field
