"""Core bridge — orchestrates the Ollama ↔ MCP tool-calling loop."""

import asyncio
import json
import logging
from typing import AsyncGenerator

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from .config import Config
from .mcp_client import McpManager, McpTool
from .ollama import OllamaClient, mcp_tools_to_ollama_format

logger = logging.getLogger(__name__)
console = Console()

MAX_TOOL_ROUNDS = 10  # Safety limit on tool-call loops


class Bridge:
    """Main bridge between Ollama and MCP servers."""

    def __init__(self, config: Config):
        self.config = config
        self.mcp = McpManager()
        self.ollama = OllamaClient(config.ollama_host, config.model)
        self.messages: list[dict] = []
        self.ollama_tools: list[dict] = []

    async def start(self):
        """Initialize connections to MCP servers and prepare tools."""
        if not self.config.servers:
            console.print("[yellow]No MCP servers configured. Running in plain chat mode.[/yellow]")
            return

        console.print(f"[dim]Connecting to {len(self.config.servers)} MCP server(s)...[/dim]")
        tools = await self.mcp.connect(self.config.servers)

        if tools:
            self.ollama_tools = mcp_tools_to_ollama_format(tools)
            console.print(f"[green]✓ Loaded {len(tools)} tool(s):[/green]")
            for tool in tools:
                console.print(f"  [cyan]{tool.name}[/cyan] — {tool.description[:80]}")
        else:
            console.print("[yellow]No tools available from MCP servers.[/yellow]")

        if self.config.system_prompt:
            self.messages.append({"role": "system", "content": self.config.system_prompt})

    async def chat(self, user_message: str) -> str:
        """Process a user message through the bridge. Returns the final assistant response."""
        self.messages.append({"role": "user", "content": user_message})

        for round_num in range(MAX_TOOL_ROUNDS):
            response = await self.ollama.chat(
                messages=self.messages,
                tools=self.ollama_tools if self.ollama_tools else None,
            )

            # Check for tool calls
            tool_calls = response.get("tool_calls", [])

            if not tool_calls:
                # No tool calls — this is the final response
                content = response.get("content", "")
                self.messages.append({"role": "assistant", "content": content})
                return content

            # Process tool calls
            self.messages.append(response)  # Add assistant message with tool_calls

            for call in tool_calls:
                func = call.get("function", {})
                tool_name = func.get("name", "")
                arguments = func.get("arguments", {})

                console.print(f"  [dim]→ Calling[/dim] [cyan]{tool_name}[/cyan]", end="")
                if arguments:
                    args_short = json.dumps(arguments)
                    if len(args_short) > 80:
                        args_short = args_short[:77] + "..."
                    console.print(f" [dim]{args_short}[/dim]")
                else:
                    console.print()

                result = await self.mcp.call_tool(tool_name, arguments)

                # Truncate very long results
                if len(result) > 8000:
                    result = result[:8000] + f"\n... [truncated, {len(result)} chars total]"

                console.print(f"  [dim]← {len(result)} chars[/dim]")

                self.messages.append({
                    "role": "tool",
                    "content": result,
                })

        return "[Tool call loop exceeded maximum rounds]"

    async def close(self):
        """Clean up all connections."""
        await self.mcp.close()
        await self.ollama.close()


async def run_interactive(config: Config):
    """Run the interactive chat loop."""
    bridge = Bridge(config)

    console.print(Panel(
        f"[bold]ollamcp[/bold] — Ollama × MCP Bridge\n"
        f"Model: [cyan]{config.model}[/cyan]  |  "
        f"Servers: [cyan]{len(config.servers)}[/cyan]  |  "
        f"Host: [dim]{config.ollama_host}[/dim]\n"
        f"Type [bold]/quit[/bold] to exit, [bold]/tools[/bold] to list tools, [bold]/model NAME[/bold] to switch",
        border_style="blue",
    ))

    try:
        await bridge.start()
        console.print()

        while True:
            try:
                user_input = console.input("[bold green]you>[/bold green] ").strip()
            except (EOFError, KeyboardInterrupt):
                break

            if not user_input:
                continue

            if user_input == "/quit":
                break
            elif user_input == "/tools":
                tools = bridge.mcp.get_tools()
                if tools:
                    for t in tools:
                        console.print(f"  [cyan]{t.name}[/cyan] ({t.server_name}) — {t.description[:60]}")
                else:
                    console.print("[dim]No tools loaded.[/dim]")
                continue
            elif user_input.startswith("/model "):
                new_model = user_input[7:].strip()
                bridge.ollama.model = new_model
                config.model = new_model
                console.print(f"[green]Switched to model: {new_model}[/green]")
                continue
            elif user_input == "/clear":
                bridge.messages.clear()
                if config.system_prompt:
                    bridge.messages.append({"role": "system", "content": config.system_prompt})
                console.print("[dim]Conversation cleared.[/dim]")
                continue

            try:
                response = await bridge.chat(user_input)
                console.print()
                console.print(Markdown(response))
                console.print()
            except httpx.ConnectError:
                console.print(f"[red]Cannot connect to Ollama at {config.ollama_host}. Is it running?[/red]")
            except httpx.HTTPStatusError as e:
                console.print(f"[red]Ollama error: {e.response.status_code} — {e.response.text[:200]}[/red]")
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
                logger.exception("Chat error")

    finally:
        await bridge.close()
        console.print("[dim]Goodbye.[/dim]")


async def run_single(config: Config, prompt: str):
    """Run a single prompt (non-interactive mode)."""
    bridge = Bridge(config)
    try:
        await bridge.start()
        response = await bridge.chat(prompt)
        console.print(Markdown(response))
    finally:
        await bridge.close()
