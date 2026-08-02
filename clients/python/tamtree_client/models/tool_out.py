from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.tool_out_annotations import ToolOutAnnotations
    from ..models.tool_out_input_schema import ToolOutInputSchema
    from ..models.tool_spec import ToolSpec


T = TypeVar("T", bound="ToolOut")


@_attrs_define
class ToolOut:
    """
    Attributes:
        description (str):
        id (str):
        kind (str):
        name (str):
        review_status (str):
        side_effecting (bool):
        spec (ToolSpec):
        annotations (Union[Unset, ToolOutAnnotations]):
        egress_allowlist (Union[Unset, list[str]]):
        endpoint (Union[None, Unset, str]):
        entrypoint (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        input_schema (Union[Unset, ToolOutInputSchema]):
        mcp_server_id (Union[None, Unset, str]):
        mcp_server_name (Union[None, Unset, str]):
    """

    description: str
    id: str
    kind: str
    name: str
    review_status: str
    side_effecting: bool
    spec: "ToolSpec"
    annotations: Union[Unset, "ToolOutAnnotations"] = UNSET
    egress_allowlist: Union[Unset, list[str]] = UNSET
    endpoint: Union[None, Unset, str] = UNSET
    entrypoint: Union[None, Unset, str] = UNSET
    flow_id: Union[None, Unset, str] = UNSET
    input_schema: Union[Unset, "ToolOutInputSchema"] = UNSET
    mcp_server_id: Union[None, Unset, str] = UNSET
    mcp_server_name: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        description = self.description

        id = self.id

        kind = self.kind

        name = self.name

        review_status = self.review_status

        side_effecting = self.side_effecting

        spec = self.spec.to_dict()

        annotations: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.annotations, Unset):
            annotations = self.annotations.to_dict()

        egress_allowlist: Union[Unset, list[str]] = UNSET
        if not isinstance(self.egress_allowlist, Unset):
            egress_allowlist = self.egress_allowlist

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

        flow_id: Union[None, Unset, str]
        if isinstance(self.flow_id, Unset):
            flow_id = UNSET
        else:
            flow_id = self.flow_id

        input_schema: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.input_schema, Unset):
            input_schema = self.input_schema.to_dict()

        mcp_server_id: Union[None, Unset, str]
        if isinstance(self.mcp_server_id, Unset):
            mcp_server_id = UNSET
        else:
            mcp_server_id = self.mcp_server_id

        mcp_server_name: Union[None, Unset, str]
        if isinstance(self.mcp_server_name, Unset):
            mcp_server_name = UNSET
        else:
            mcp_server_name = self.mcp_server_name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "description": description,
                "id": id,
                "kind": kind,
                "name": name,
                "review_status": review_status,
                "side_effecting": side_effecting,
                "spec": spec,
            }
        )
        if annotations is not UNSET:
            field_dict["annotations"] = annotations
        if egress_allowlist is not UNSET:
            field_dict["egress_allowlist"] = egress_allowlist
        if endpoint is not UNSET:
            field_dict["endpoint"] = endpoint
        if entrypoint is not UNSET:
            field_dict["entrypoint"] = entrypoint
        if flow_id is not UNSET:
            field_dict["flow_id"] = flow_id
        if input_schema is not UNSET:
            field_dict["input_schema"] = input_schema
        if mcp_server_id is not UNSET:
            field_dict["mcp_server_id"] = mcp_server_id
        if mcp_server_name is not UNSET:
            field_dict["mcp_server_name"] = mcp_server_name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.tool_out_annotations import ToolOutAnnotations
        from ..models.tool_out_input_schema import ToolOutInputSchema
        from ..models.tool_spec import ToolSpec

        d = dict(src_dict)
        description = d.pop("description")

        id = d.pop("id")

        kind = d.pop("kind")

        name = d.pop("name")

        review_status = d.pop("review_status")

        side_effecting = d.pop("side_effecting")

        spec = ToolSpec.from_dict(d.pop("spec"))

        _annotations = d.pop("annotations", UNSET)
        annotations: Union[Unset, ToolOutAnnotations]
        if isinstance(_annotations, Unset):
            annotations = UNSET
        else:
            annotations = ToolOutAnnotations.from_dict(_annotations)

        egress_allowlist = cast(list[str], d.pop("egress_allowlist", UNSET))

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

        def _parse_flow_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        flow_id = _parse_flow_id(d.pop("flow_id", UNSET))

        _input_schema = d.pop("input_schema", UNSET)
        input_schema: Union[Unset, ToolOutInputSchema]
        if isinstance(_input_schema, Unset):
            input_schema = UNSET
        else:
            input_schema = ToolOutInputSchema.from_dict(_input_schema)

        def _parse_mcp_server_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        mcp_server_id = _parse_mcp_server_id(d.pop("mcp_server_id", UNSET))

        def _parse_mcp_server_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        mcp_server_name = _parse_mcp_server_name(d.pop("mcp_server_name", UNSET))

        tool_out = cls(
            description=description,
            id=id,
            kind=kind,
            name=name,
            review_status=review_status,
            side_effecting=side_effecting,
            spec=spec,
            annotations=annotations,
            egress_allowlist=egress_allowlist,
            endpoint=endpoint,
            entrypoint=entrypoint,
            flow_id=flow_id,
            input_schema=input_schema,
            mcp_server_id=mcp_server_id,
            mcp_server_name=mcp_server_name,
        )

        tool_out.additional_properties = d
        return tool_out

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
