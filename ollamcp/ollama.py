"""Ollama API client with tool-calling support."""

import json
import logging
from typing import Any

import httpx

from .mcp_client import McpTool

logger = logging.getLogger(__name__)


def mcp_tools_to_ollama_format(tools: list[McpTool]) -> list[dict]:
    """Convert MCP tool definitions to Ollama's tool-calling format."""
    ollama_tools = []
    for tool in tools:
        # Clean up the input schema for Ollama
        schema = dict(tool.input_schema)
        schema.pop("additionalProperties", None)

        ollama_tools.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": schema,
            }
        })
    return ollama_tools


class OllamaClient:
    """Chat with Ollama models, handling tool calls."""

    def __init__(self, host: str, model: str):
        self.host = host.rstrip("/")
        self.model = model
        self.client = httpx.AsyncClient(timeout=120.0)

    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
    ) -> dict:
        """Send a chat request to Ollama. Returns the response message."""
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools

        resp = await self.client.post(f"{self.host}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {})

    async def check_model(self) -> bool:
        """Check if the model is available."""
        try:
            resp = await self.client.get(f"{self.host}/api/tags")
            resp.raise_for_status()
            models = resp.json().get("models", [])
            return any(m["name"].startswith(self.model.split(":")[0]) for m in models)
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        """List available models."""
        try:
            resp = await self.client.get(f"{self.host}/api/tags")
            resp.raise_for_status()
            return [m["name"] for m in resp.json().get("models", [])]
        except Exception:
            return []

    async def close(self):
        await self.client.aclose()
