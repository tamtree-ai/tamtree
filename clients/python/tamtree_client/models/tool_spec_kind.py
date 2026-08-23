from enum import Enum


class ToolSpecKind(str, Enum):
    APP = "app"
    CODE = "code"
    COMMUNITY = "community"
    CURATED = "curated"
    MCP_EXTERNAL = "mcp_external"
    NATIVE = "native"

    def __str__(self) -> str:
        return str(self.value)
