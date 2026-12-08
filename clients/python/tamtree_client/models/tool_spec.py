from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.tool_spec_kind import ToolSpecKind
from ..models.tool_spec_retry import ToolSpecRetry
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.tool_spec_config import ToolSpecConfig
    from ..models.tool_spec_input_schema import ToolSpecInputSchema


T = TypeVar("T", bound="ToolSpec")


@_attrs_define
class ToolSpec:
    """
    Attributes:
        id (str):
        kind (ToolSpecKind):
        allow_autonomous (Union[Unset, bool]):  Default: False.
        config (Union[Unset, ToolSpecConfig]):
        description (Union[Unset, str]):  Default: ''.
        egress (Union[Unset, bool]):  Default: False.
        endpoint (Union[None, Unset, str]):
        entrypoint (Union[None, Unset, str]):
        input_schema (Union[Unset, ToolSpecInputSchema]):
        mcp_server_id (Union[None, Unset, str]):
        retry (Union[Unset, ToolSpecRetry]):  Default: ToolSpecRetry.SIDE_EFFECT.
        side_effecting (Union[Unset, bool]):  Default: False.
        untrusted_source (Union[Unset, bool]):  Default: False.
    """

    id: str
    kind: ToolSpecKind
    allow_autonomous: Union[Unset, bool] = False
    config: Union[Unset, "ToolSpecConfig"] = UNSET
    description: Union[Unset, str] = ""
    egress: Union[Unset, bool] = False
    endpoint: Union[None, Unset, str] = UNSET
    entrypoint: Union[None, Unset, str] = UNSET
    input_schema: Union[Unset, "ToolSpecInputSchema"] = UNSET
    mcp_server_id: Union[None, Unset, str] = UNSET
    retry: Union[Unset, ToolSpecRetry] = ToolSpecRetry.SIDE_EFFECT
    side_effecting: Union[Unset, bool] = False
    untrusted_source: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        kind = self.kind.value

        allow_autonomous = self.allow_autonomous

        config: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        description = self.description

        egress = self.egress

        endpoint: Union[None, Unset, str]
        if isinstance(self.endpoint, Unset):
            endpoint = UNSET
        else:
            endpoint = self.endpoint

        entrypoint: Union[None, Unset, str]
        if isinstance(self.entrypoint, Unset):
            entrypoint = UNSET
        else:
            entrypoint = self.entrypoint

        input_schema: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.input_schema, Unset):
            input_schema = self.input_schema.to_dict()

        mcp_server_id: Union[None, Unset, str]
        if isinstance(self.mcp_server_id, Unset):
            mcp_server_id = UNSET
        else:
            mcp_server_id = self.mcp_server_id

        retry: Union[Unset, str] = UNSET
        if not isinstance(self.retry, Unset):
            retry = self.retry.value

        side_effecting = self.side_effecting

        untrusted_source = self.untrusted_source

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "kind": kind,
            }
        )
        if allow_autonomous is not UNSET:
            field_dict["allow_autonomous"] = allow_autonomous
        if config is not UNSET:
            field_dict["config"] = config
        if description is not UNSET:
            field_dict["description"] = description
        if egress is not UNSET:
            field_dict["egress"] = egress
        if endpoint is not UNSET:
            field_dict["endpoint"] = endpoint
        if entrypoint is not UNSET:
            field_dict["entrypoint"] = entrypoint
        if input_schema is not UNSET:
            field_dict["input_schema"] = input_schema
        if mcp_server_id is not UNSET:
            field_dict["mcp_server_id"] = mcp_server_id
        if retry is not UNSET:
            field_dict["retry"] = retry
        if side_effecting is not UNSET:
            field_dict["side_effecting"] = side_effecting
        if untrusted_source is not UNSET:
            field_dict["untrusted_source"] = untrusted_source

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.tool_spec_config import ToolSpecConfig
        from ..models.tool_spec_input_schema import ToolSpecInputSchema

        d = dict(src_dict)
        id = d.pop("id")

        kind = ToolSpecKind(d.pop("kind"))

        allow_autonomous = d.pop("allow_autonomous", UNSET)

        _config = d.pop("config", UNSET)
        config: Union[Unset, ToolSpecConfig]
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = ToolSpecConfig.from_dict(_config)

        description = d.pop("description", UNSET)

        egress = d.pop("egress", UNSET)

        def _parse_endpoint(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        endpoint = _parse_endpoint(d.pop("endpoint", UNSET))

        def _parse_entrypoint(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        entrypoint = _parse_entrypoint(d.pop("entrypoint", UNSET))

        _input_schema = d.pop("input_schema", UNSET)
        input_schema: Union[Unset, ToolSpecInputSchema]
        if isinstance(_input_schema, Unset):
            input_schema = UNSET
        else:
            input_schema = ToolSpecInputSchema.from_dict(_input_schema)

        def _parse_mcp_server_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        mcp_server_id = _parse_mcp_server_id(d.pop("mcp_server_id", UNSET))

        _retry = d.pop("retry", UNSET)
        retry: Union[Unset, ToolSpecRetry]
        if isinstance(_retry, Unset):
            retry = UNSET
        else:
            retry = ToolSpecRetry(_retry)

        side_effecting = d.pop("side_effecting", UNSET)

        untrusted_source = d.pop("untrusted_source", UNSET)

        tool_spec = cls(
            id=id,
            kind=kind,
            allow_autonomous=allow_autonomous,
            config=config,
            description=description,
            egress=egress,
            endpoint=endpoint,
            entrypoint=entrypoint,
            input_schema=input_schema,
            mcp_server_id=mcp_server_id,
            retry=retry,
            side_effecting=side_effecting,
            untrusted_source=untrusted_source,
        )

        tool_spec.additional_properties = d
        return tool_spec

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
