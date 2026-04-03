"""MCP client — connects to MCP servers via stdio and manages tool calls."""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import McpServerConfig

logger = logging.getLogger(__name__)


@dataclass
class McpTool:
    """A tool exposed by an MCP server."""
    server_name: str
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass
class McpManager:
    """Manages connections to multiple MCP servers."""
    _sessions: dict[str, ClientSession] = field(default_factory=dict)
    _tools: list[McpTool] = field(default_factory=list)
    _tool_to_server: dict[str, str] = field(default_factory=dict)
    _contexts: list[Any] = field(default_factory=list)

    async def connect(self, server_configs: list[McpServerConfig]) -> list[McpTool]:
        """Connect to all configured MCP servers and collect their tools."""
        for server_conf in server_configs:
            try:
                await self._connect_server(server_conf)
            except Exception as e:
                logger.error(f"Failed to connect to MCP server '{server_conf.name}': {e}")
        return self._tools

    async def _connect_server(self, conf: McpServerConfig):
        """Connect to a single MCP server."""
        params = StdioServerParameters(
            command=conf.command,
            args=conf.args,
            env=conf.env if conf.env else None,
        )

        # Create the stdio client context
        ctx = stdio_client(params)
        streams = await ctx.__aenter__()
        self._contexts.append(ctx)

        # Create session
        session = ClientSession(*streams)
        await session.__aenter__()
        self._contexts.append(session)

        await session.initialize()
        self._sessions[conf.name] = session

        # List tools
        result = await session.list_tools()
        for tool in result.tools:
            qualified_name = f"{conf.name}__{tool.name}" if self._has_name_conflict(tool.name) else tool.name
            mcp_tool = McpTool(
                server_name=conf.name,
                name=qualified_name,
                description=tool.description or "",
                input_schema=tool.inputSchema,
            )
            self._tools.append(mcp_tool)
            self._tool_to_server[qualified_name] = conf.name

    def _has_name_conflict(self, name: str) -> bool:
        return any(t.name == name for t in self._tools)

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> str:
        """Call a tool on the appropriate MCP server."""
        server_name = self._tool_to_server.get(tool_name)
        if not server_name:
            return f"Error: Unknown tool '{tool_name}'"

        session = self._sessions.get(server_name)
        if not session:
            return f"Error: No session for server '{server_name}'"

        # Strip server prefix if we added one
        actual_name = tool_name.split("__", 1)[-1] if "__" in tool_name else tool_name

        try:
            result = await session.call_tool(actual_name, arguments)
            parts = []
            for content in result.content:
                if hasattr(content, "text"):
                    parts.append(content.text)
                elif hasattr(content, "data"):
                    parts.append(f"[Binary data: {content.mimeType}]")
                else:
                    parts.append(str(content))
            return "\n".join(parts)
        except Exception as e:
            return f"Error calling tool '{tool_name}': {e}"

    async def close(self):
        """Close all sessions and connections."""
        for ctx in reversed(self._contexts):
            try:
                await ctx.__aexit__(None, None, None)
            except Exception:
                pass
        self._sessions.clear()
        self._tools.clear()
        self._tool_to_server.clear()
        self._contexts.clear()

    def get_tools(self) -> list[McpTool]:
        return self._tools
