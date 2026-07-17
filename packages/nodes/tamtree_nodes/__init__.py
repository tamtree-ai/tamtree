"""Tamtree built-in nodes (WS2) — a first-party plugin: everything here
registers through the same `tamtree.nodes` / `tamtree.tools` entry points
any third-party plugin would use (D10)."""

from typing import Any

from tamtree_nodes.code import CodeNode, SubprocessToolRuntime
from tamtree_nodes.connectors import CONNECTOR_NODES
from tamtree_nodes.connectors.launch import (
    GitHubCreateIssueNode,
    GmailSendNode,
    GoogleSheetsAppendNode,
    NotionCreatePageNode,
    PostgresQueryNode,
    S3PutObjectNode,
    SlackPostMessageNode,
    TelegramSendMessageNode,
)
from tamtree_nodes.http import HttpRequestNode
from tamtree_nodes.triggers import PollTriggerNode
from tamtree_nodes.utility import (
    CrewNode,
    ErrorTriggerNode,
    FilterNode,
    IfNode,
    ManualTriggerNode,
    MergeNode,
    NoOpNode,
    ScheduleTriggerNode,
    SetNode,
    SubworkflowNode,
    SubworkflowTriggerNode,
    SwitchNode,
    WaitNode,
    WebhookTriggerNode,
)

__version__ = "0.1.0.dev0"

UtilityNode = (
    ManualTriggerNode
    | NoOpNode
    | SetNode
    | IfNode
    | SwitchNode
    | MergeNode
    | FilterNode
    | WaitNode
    | CrewNode
    | SubworkflowNode
    | SubworkflowTriggerNode
    | ErrorTriggerNode
    | WebhookTriggerNode
    | ScheduleTriggerNode
    | CodeNode
    | HttpRequestNode
    | PollTriggerNode
    | SlackPostMessageNode
    | GitHubCreateIssueNode
    | TelegramSendMessageNode
    | NotionCreatePageNode
    | GoogleSheetsAppendNode
    | GmailSendNode
    | S3PutObjectNode
    | PostgresQueryNode
)

# `tamtree.nodes` entry-point target: the registry registers each instance
# under its `name` attribute.
UTILITY_NODES: list[Any] = [
    ManualTriggerNode(),
    NoOpNode(),
    SetNode(),
    IfNode(),
    SwitchNode(),
    MergeNode(),
    FilterNode(),
    WaitNode(),
    CrewNode(),
    SubworkflowNode(),
    SubworkflowTriggerNode(),
    ErrorTriggerNode(),
    WebhookTriggerNode(),
    ScheduleTriggerNode(),
    CodeNode(),
    HttpRequestNode(),
    PollTriggerNode(),
    *CONNECTOR_NODES,
]

__all__ = [
    "CONNECTOR_NODES",
    "UTILITY_NODES",
    "CodeNode",
    "CrewNode",
    "ErrorTriggerNode",
    "FilterNode",
    "HttpRequestNode",
    "IfNode",
    "ManualTriggerNode",
    "MergeNode",
    "NoOpNode",
    "PollTriggerNode",
    "ScheduleTriggerNode",
    "SetNode",
    "SubprocessToolRuntime",
    "SubworkflowNode",
    "SubworkflowTriggerNode",
    "SwitchNode",
    "WaitNode",
    "WebhookTriggerNode",
]
