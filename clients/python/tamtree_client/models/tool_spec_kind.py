from enum import Enum


class ToolSpecKind(str, Enum):
    CODE = "code"
    COMMUNITY = "community"
    MCP_EXTERNAL = "mcp_external"
    NATIVE = "native"

    def __str__(self) -> str:
        return str(self.value)
