from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.kb_pipeline_on_error import KbPipelineOnError
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.stage_ref import StageRef


T = TypeVar("T", bound="KbPipeline")


@_attrs_define
class KbPipeline:
    """
    Attributes:
        chunker (Union['StageRef', None, Unset]):
        enrichers (Union[Unset, list['StageRef']]):
        on_error (Union[Unset, KbPipelineOnError]):  Default: KbPipelineOnError.FALLBACK.
        parser (Union['StageRef', None, Unset]):
    """

    chunker: Union["StageRef", None, Unset] = UNSET
    enrichers: Union[Unset, list["StageRef"]] = UNSET
    on_error: Union[Unset, KbPipelineOnError] = KbPipelineOnError.FALLBACK
    parser: Union["StageRef", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.stage_ref import StageRef

        chunker: Union[None, Unset, dict[str, Any]]
        if isinstance(self.chunker, Unset):
            chunker = UNSET
        elif isinstance(self.chunker, StageRef):
            chunker = self.chunker.to_dict()
        else:
            chunker = self.chunker

        enrichers: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.enrichers, Unset):
            enrichers = []
            for enrichers_item_data in self.enrichers:
                enrichers_item = enrichers_item_data.to_dict()
                enrichers.append(enrichers_item)

        on_error: Union[Unset, str] = UNSET
        if not isinstance(self.on_error, Unset):
            on_error = self.on_error.value

        parser: Union[None, Unset, dict[str, Any]]
        if isinstance(self.parser, Unset):
            parser = UNSET
        elif isinstance(self.parser, StageRef):
            parser = self.parser.to_dict()
        else:
            parser = self.parser

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if chunker is not UNSET:
            field_dict["chunker"] = chunker
        if enrichers is not UNSET:
            field_dict["enrichers"] = enrichers
        if on_error is not UNSET:
            field_dict["on_error"] = on_error
        if parser is not UNSET:
            field_dict["parser"] = parser

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.stage_ref import StageRef

        d = dict(src_dict)

        def _parse_chunker(data: object) -> Union["StageRef", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                chunker_type_0 = StageRef.from_dict(data)

                return chunker_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StageRef", None, Unset], data)

        chunker = _parse_chunker(d.pop("chunker", UNSET))

        enrichers = []
        _enrichers = d.pop("enrichers", UNSET)
        for enrichers_item_data in _enrichers or []:
            enrichers_item = StageRef.from_dict(enrichers_item_data)

            enrichers.append(enrichers_item)

        _on_error = d.pop("on_error", UNSET)
        on_error: Union[Unset, KbPipelineOnError]
        if isinstance(_on_error, Unset):
            on_error = UNSET
        else:
            on_error = KbPipelineOnError(_on_error)

        def _parse_parser(data: object) -> Union["StageRef", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                parser_type_0 = StageRef.from_dict(data)

                return parser_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StageRef", None, Unset], data)

        parser = _parse_parser(d.pop("parser", UNSET))

        kb_pipeline = cls(
            chunker=chunker,
            enrichers=enrichers,
            on_error=on_error,
            parser=parser,
        )

        kb_pipeline.additional_properties = d
        return kb_pipeline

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
