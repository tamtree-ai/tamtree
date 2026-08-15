from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.schema_gen_out_json_schema_type_0 import SchemaGenOutJsonSchemaType0
    from ..models.schema_gen_out_usage import SchemaGenOutUsage


T = TypeVar("T", bound="SchemaGenOut")


@_attrs_define
class SchemaGenOut:
    """The guess, for the author to review. `json_schema` is `None` when the
    model produced nothing usable — an honest empty answer, not a 500, because
    this is an optional assist on a param that is allowed to stay empty.

        Attributes:
            json_schema (Union['SchemaGenOutJsonSchemaType0', None, Unset]):
            model_profile_id (Union[None, Unset, str]):
            summary (Union[Unset, str]):  Default: ''.
            usage (Union[Unset, SchemaGenOutUsage]):
    """

    json_schema: Union["SchemaGenOutJsonSchemaType0", None, Unset] = UNSET
    model_profile_id: Union[None, Unset, str] = UNSET
    summary: Union[Unset, str] = ""
    usage: Union[Unset, "SchemaGenOutUsage"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.schema_gen_out_json_schema_type_0 import SchemaGenOutJsonSchemaType0

        json_schema: Union[None, Unset, dict[str, Any]]
        if isinstance(self.json_schema, Unset):
            json_schema = UNSET
        elif isinstance(self.json_schema, SchemaGenOutJsonSchemaType0):
            json_schema = self.json_schema.to_dict()
        else:
            json_schema = self.json_schema

        model_profile_id: Union[None, Unset, str]
        if isinstance(self.model_profile_id, Unset):
            model_profile_id = UNSET
        else:
            model_profile_id = self.model_profile_id

        summary = self.summary

        usage: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.usage, Unset):
            usage = self.usage.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if json_schema is not UNSET:
            field_dict["json_schema"] = json_schema
        if model_profile_id is not UNSET:
            field_dict["model_profile_id"] = model_profile_id
        if summary is not UNSET:
            field_dict["summary"] = summary
        if usage is not UNSET:
            field_dict["usage"] = usage

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.schema_gen_out_json_schema_type_0 import SchemaGenOutJsonSchemaType0
        from ..models.schema_gen_out_usage import SchemaGenOutUsage

        d = dict(src_dict)

        def _parse_json_schema(data: object) -> Union["SchemaGenOutJsonSchemaType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                json_schema_type_0 = SchemaGenOutJsonSchemaType0.from_dict(data)

                return json_schema_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SchemaGenOutJsonSchemaType0", None, Unset], data)

        json_schema = _parse_json_schema(d.pop("json_schema", UNSET))

        def _parse_model_profile_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile_id = _parse_model_profile_id(d.pop("model_profile_id", UNSET))

        summary = d.pop("summary", UNSET)

        _usage = d.pop("usage", UNSET)
        usage: Union[Unset, SchemaGenOutUsage]
        if isinstance(_usage, Unset):
            usage = UNSET
        else:
            usage = SchemaGenOutUsage.from_dict(_usage)

        schema_gen_out = cls(
            json_schema=json_schema,
            model_profile_id=model_profile_id,
            summary=summary,
            usage=usage,
        )

        schema_gen_out.additional_properties = d
        return schema_gen_out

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
