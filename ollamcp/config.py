"""Configuration loading for MCP servers."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_PATHS = [
    Path("ollamcp.json"),
    Path.home() / ".config" / "ollamcp" / "config.json",
]

DEFAULT_MODEL = "qwen2.5:7b"
DEFAULT_OLLAMA_HOST = "http://localhost:11434"


@dataclass
class McpServerConfig:
    """Configuration for a single MCP server."""
    name: str
    command: str
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)


@dataclass
class Config:
    """Top-level configuration."""
    model: str = DEFAULT_MODEL
    ollama_host: str = DEFAULT_OLLAMA_HOST
    system_prompt: str = ""
    servers: list[McpServerConfig] = field(default_factory=list)


def load_config(path: str | None = None) -> Config:
    """Load config from file. Falls back to defaults if no config found."""
    config_path = None

    if path:
        config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")
    else:
        for p in DEFAULT_CONFIG_PATHS:
            if p.exists():
                config_path = p
                break

    if config_path is None:
        return Config()

    with open(config_path) as f:
        raw = json.load(f)

    servers = []
    for name, server_conf in raw.get("mcpServers", {}).items():
        env = {**os.environ, **server_conf.get("env", {})}
        servers.append(McpServerConfig(
            name=name,
            command=server_conf["command"],
            args=server_conf.get("args", []),
            env=env,
        ))

    return Config(
        model=raw.get("model", DEFAULT_MODEL),
        ollama_host=raw.get("ollamaHost", DEFAULT_OLLAMA_HOST),
        system_prompt=raw.get("systemPrompt", ""),
        servers=servers,
    )
