"""Project scaffolds emitted by `tamtree new` (§18.2, DP-A/R2).

`new tool --mcp` renders a standalone MCP-server project. MCP is Tamtree's
official custom-tool path on Cloud (docs/cloud-extensibility): the developer's
code runs as its own process — a workspace binds the server as a `requires.mcp`
slot (§17.9 v2) and never runs the code in-process. Rendering is pure (a path→
content map) so it is trivially testable; the CLI writes the map to disk.

Templates use `__NAME__` (the distribution name) and `__PKG__` (the importable
package name) placeholders rather than `str.format`, so the literal braces in
`launch.json` and Python set/dict literals need no escaping.
"""

from __future__ import annotations

import re

__all__ = ["ScaffoldError", "render_mcp_tool_scaffold", "slug_to_package"]


class ScaffoldError(Exception):
    """The requested scaffold name is not usable as a project/package name."""


_NAME = re.compile(r"^[a-z][a-z0-9-]*[a-z0-9]$")


def slug_to_package(name: str) -> str:
    """`orders-mcp` -> `orders_mcp` (the importable package name)."""
    return name.replace("-", "_")


def _validate_name(name: str) -> None:
    if not _NAME.match(name):
        raise ScaffoldError(
            f"{name!r} is not a valid project name — use lowercase letters, digits, "
            "and hyphens (e.g. 'orders-mcp')"
        )


def _fill(template: str, *, name: str, pkg: str) -> str:
    return template.replace("__NAME__", name).replace("__PKG__", pkg)


def render_mcp_tool_scaffold(name: str) -> dict[str, str]:
    """Return {relative path: file content} for an MCP-server project."""
    _validate_name(name)
    pkg = slug_to_package(name)

    def fill(template: str) -> str:
        return _fill(template, name=name, pkg=pkg)

    return {
        "pyproject.toml": fill(_PYPROJECT),
        "README.md": fill(_README),
        f"src/{pkg}/__init__.py": '"""An MCP server exposing custom tools to Tamtree."""\n',
        f"src/{pkg}/tools.py": _TOOLS,
        f"src/{pkg}/server.py": fill(_SERVER),
        "tests/__init__.py": "",
        "tests/test_tools.py": fill(_TEST_TOOLS),
        "tests/test_server.py": fill(_TEST_SERVER),
        ".vscode/launch.json": fill(_LAUNCH),
        ".gitignore": ".venv/\n__pycache__/\ndist/\n*.egg-info/\n",
    }


_PYPROJECT = '''\
[project]
name = "__NAME__"
version = "0.1.0"
description = "An MCP server exposing custom tools to Tamtree."
requires-python = ">=3.11"
# MCP is the only runtime dependency — the server speaks the protocol Tamtree
# binds to. Add your tool's own dependencies here.
dependencies = ["mcp>=1.0"]

[project.scripts]
__NAME__ = "__PKG__.server:main"

[dependency-groups]
dev = ["pytest>=8", "anyio>=4"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/__PKG__"]
'''


_TOOLS = '''\
"""The tools this MCP server exposes.

Keep the logic here as ordinary typed functions — pure, unit-testable, and
debuggable with a plain breakpoint. `server.py` is only a thin MCP adapter over
them, so you never have to run the protocol to test your tool.
"""

from dataclasses import dataclass


@dataclass
class Greeting:
    message: str


def greet(name: str, *, excited: bool = False) -> Greeting:
    """Return a friendly greeting for `name`. Replace this with your real tool."""
    punctuation = "!" if excited else "."
    return Greeting(message=f"Hello, {name}{punctuation}")
'''


_SERVER = '''\
"""An MCP server exposing this project's tools over stdio.

Run it locally under the debugger with the bundled `.vscode/launch.json` (F5),
or from the terminal with `__NAME__` (the console script). Register it in a
Tamtree workspace and bind it to a template's `requires.mcp` slot (§17.9 v2).
"""

from mcp.server.fastmcp import FastMCP

from __PKG__.tools import greet

mcp = FastMCP("__NAME__")


@mcp.tool()
def greet_tool(name: str, excited: bool = False) -> str:
    """Greet someone by name."""
    return greet(name, excited=excited).message


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
'''


_TEST_TOOLS = '''\
from __PKG__.tools import greet


def test_greet_plain() -> None:
    assert greet("Ada").message == "Hello, Ada."


def test_greet_excited() -> None:
    assert greet("Ada", excited=True).message == "Hello, Ada!"
'''


_TEST_SERVER = '''\
"""The server starts and lists its tool over stdio (the real MCP handshake)."""

import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_server_lists_tool_over_stdio() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "__PKG__.server"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
    assert "greet_tool" in {tool.name for tool in tools.tools}
'''


_LAUNCH = '''\
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Debug __NAME__ (MCP server)",
      "type": "debugpy",
      "request": "launch",
      "module": "__PKG__.server",
      "console": "integratedTerminal",
      "env": { "PYTHONPATH": "${workspaceFolder}/src" },
      "justMyCode": false
    }
  ]
}
'''


_README = '''\
# __NAME__

A standalone [MCP](https://modelcontextprotocol.io) server exposing custom tools
to Tamtree. Your code runs as its own process — Tamtree binds this server as a
`requires.mcp` slot and never runs your code in-process (see
`docs/cloud-extensibility.md`).

## Develop

```sh
uv sync
uv run pytest            # tool logic + a real stdio handshake
uv run __NAME__          # start the server on stdio
```

Press **F5** in VS Code to run the server under the debugger.

## Add a tool

1. Write a typed function in `src/__PKG__/tools.py`.
2. Register it with `@mcp.tool()` in `src/__PKG__/server.py`.
3. Test it directly in `tests/test_tools.py`.
'''
