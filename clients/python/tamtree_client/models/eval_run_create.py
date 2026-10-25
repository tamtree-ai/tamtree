from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_run_create_definition_type_0 import EvalRunCreateDefinitionType0


T = TypeVar("T", bound="EvalRunCreate")


@_attrs_define
class EvalRunCreate:
    """
    Attributes:
        flow_id (str):
        case_ids (Union[None, Unset, list[str]]):
        definition (Union['EvalRunCreateDefinitionType0', None, Unset]):
        draft (Union[Unset, bool]):  Default: False.
        flow_version (Union[None, Unset, int]):
    """

    flow_id: str
    case_ids: Union[None, Unset, list[str]] = UNSET
    definition: Union["EvalRunCreateDefinitionType0", None, Unset] = UNSET
    draft: Union[Unset, bool] = False
    flow_version: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.eval_run_create_definition_type_0 import EvalRunCreateDefinitionType0

        flow_id = self.flow_id

        case_ids: Union[None, Unset, list[str]]
        if isinstance(self.case_ids, Unset):
            case_ids = UNSET
        elif isinstance(self.case_ids, list):
            case_ids = self.case_ids

        else:
            case_ids = self.case_ids

        definition: Union[None, Unset, dict[str, Any]]
        if isinstance(self.definition, Unset):
            definition = UNSET
        elif isinstance(self.definition, EvalRunCreateDefinitionType0):
            definition = self.definition.to_dict()
        else:
            definition = self.definition

        draft = self.draft

        flow_version: Union[None, Unset, int]
        if isinstance(self.flow_version, Unset):
            flow_version = UNSET
        else:
            flow_version = self.flow_version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "flow_id": flow_id,
            }
        )
        if case_ids is not UNSET:
            field_dict["case_ids"] = case_ids
        if definition is not UNSET:
            field_dict["definition"] = definition
        if draft is not UNSET:
            field_dict["draft"] = draft
        if flow_version is not UNSET:
            field_dict["flow_version"] = flow_version

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.eval_run_create_definition_type_0 import EvalRunCreateDefinitionType0

        d = dict(src_dict)
        flow_id = d.pop("flow_id")

        def _parse_case_ids(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                case_ids_type_0 = cast(list[str], data)

                return case_ids_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        case_ids = _parse_case_ids(d.pop("case_ids", UNSET))

        def _parse_definition(data: object) -> Union["EvalRunCreateDefinitionType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                definition_type_0 = EvalRunCreateDefinitionType0.from_dict(data)

                return definition_type_0
            except:  # noqa: E722
                pass
            return cast(Union["EvalRunCreateDefinitionType0", None, Unset], data)

        definition = _parse_definition(d.pop("definition", UNSET))

        draft = d.pop("draft", UNSET)

        def _parse_flow_version(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        flow_version = _parse_flow_version(d.pop("flow_version", UNSET))

        eval_run_create = cls(
            flow_id=flow_id,
            case_ids=case_ids,
            definition=definition,
            draft=draft,
            flow_version=flow_version,
        )

        eval_run_create.additional_properties = d
        return eval_run_create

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
