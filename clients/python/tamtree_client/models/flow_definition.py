from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.flow_definition_flow_type import FlowDefinitionFlowType
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.connection import Connection
    from ..models.flow_definition_pinned_data import FlowDefinitionPinnedData
    from ..models.flow_settings import FlowSettings
    from ..models.node_instance import NodeInstance
    from ..models.variable_spec import VariableSpec


T = TypeVar("T", bound="FlowDefinition")


@_attrs_define
class FlowDefinition:
    """
    Attributes:
        connections (list['Connection']):
        flow_type (FlowDefinitionFlowType):
        nodes (list['NodeInstance']):
        nodes_in_order (list[str]):
        api_version (Union[Literal['tamtree.dev/v1'], Unset]):  Default: 'tamtree.dev/v1'.
        pinned_data (Union[Unset, FlowDefinitionPinnedData]):
        settings (Union[Unset, FlowSettings]): Flow-level settings (WS7). `error_flow_id` names the pipeline flow to
            invoke with the error payload when a top-level run of this flow fails
            (P9.2 error workflows); the payload arrives at that flow's Error Trigger
            node. An error run never dispatches a further error run (no cascades).
        variables (Union[Unset, list['VariableSpec']]):
    """

    connections: list["Connection"]
    flow_type: FlowDefinitionFlowType
    nodes: list["NodeInstance"]
    nodes_in_order: list[str]
    api_version: Union[Literal["tamtree.dev/v1"], Unset] = "tamtree.dev/v1"
    pinned_data: Union[Unset, "FlowDefinitionPinnedData"] = UNSET
    settings: Union[Unset, "FlowSettings"] = UNSET
    variables: Union[Unset, list["VariableSpec"]] = UNSET

    def to_dict(self) -> dict[str, Any]:
        connections = []
        for connections_item_data in self.connections:
            connections_item = connections_item_data.to_dict()
            connections.append(connections_item)

        flow_type = self.flow_type.value

        nodes = []
        for nodes_item_data in self.nodes:
            nodes_item = nodes_item_data.to_dict()
            nodes.append(nodes_item)

        nodes_in_order = self.nodes_in_order

        api_version = self.api_version

        pinned_data: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.pinned_data, Unset):
            pinned_data = self.pinned_data.to_dict()

        settings: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.settings, Unset):
            settings = self.settings.to_dict()

        variables: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.variables, Unset):
            variables = []
            for variables_item_data in self.variables:
                variables_item = variables_item_data.to_dict()
                variables.append(variables_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "connections": connections,
                "flow_type": flow_type,
                "nodes": nodes,
                "nodes_in_order": nodes_in_order,
            }
        )
        if api_version is not UNSET:
            field_dict["api_version"] = api_version
        if pinned_data is not UNSET:
            field_dict["pinned_data"] = pinned_data
        if settings is not UNSET:
            field_dict["settings"] = settings
        if variables is not UNSET:
            field_dict["variables"] = variables

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.connection import Connection
        from ..models.flow_definition_pinned_data import FlowDefinitionPinnedData
        from ..models.flow_settings import FlowSettings
        from ..models.node_instance import NodeInstance
        from ..models.variable_spec import VariableSpec

        d = dict(src_dict)
        connections = []
        _connections = d.pop("connections")
        for connections_item_data in _connections:
            connections_item = Connection.from_dict(connections_item_data)

            connections.append(connections_item)

        flow_type = FlowDefinitionFlowType(d.pop("flow_type"))

        nodes = []
        _nodes = d.pop("nodes")
        for nodes_item_data in _nodes:
            nodes_item = NodeInstance.from_dict(nodes_item_data)

            nodes.append(nodes_item)

        nodes_in_order = cast(list[str], d.pop("nodes_in_order"))

        api_version = cast(Union[Literal["tamtree.dev/v1"], Unset], d.pop("api_version", UNSET))
        if api_version != "tamtree.dev/v1" and not isinstance(api_version, Unset):
            raise ValueError(f"api_version must match const 'tamtree.dev/v1', got '{api_version}'")

        _pinned_data = d.pop("pinned_data", UNSET)
        pinned_data: Union[Unset, FlowDefinitionPinnedData]
        if isinstance(_pinned_data, Unset):
            pinned_data = UNSET
        else:
            pinned_data = FlowDefinitionPinnedData.from_dict(_pinned_data)

        _settings = d.pop("settings", UNSET)
        settings: Union[Unset, FlowSettings]
        if isinstance(_settings, Unset):
            settings = UNSET
        else:
            settings = FlowSettings.from_dict(_settings)

        variables = []
        _variables = d.pop("variables", UNSET)
        for variables_item_data in _variables or []:
            variables_item = VariableSpec.from_dict(variables_item_data)

            variables.append(variables_item)

        flow_definition = cls(
            connections=connections,
            flow_type=flow_type,
            nodes=nodes,
            nodes_in_order=nodes_in_order,
            api_version=api_version,
            pinned_data=pinned_data,
            settings=settings,
            variables=variables,
        )

        return flow_definition
