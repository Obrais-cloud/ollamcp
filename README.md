# ollamcp

Bridge Ollama models to MCP tool servers. Local agentic workflows without the cloud.

Connect any [MCP](https://modelcontextprotocol.io/) tool server to any [Ollama](https://ollama.com/) model. Your local LLM can now read files, fetch URLs, query databases, and use any MCP-compatible tool — all running on your hardware.

## Install

```bash
cd ollamcp
pip install -e .
```

Requires: Python 3.11+, Ollama running locally.

## Quick Start

1. Create `ollamcp.json` in your working directory:

```json
{
  "model": "qwen2.5:7b",
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"]
    }
  }
}
```

2. Run:

```bash
ollamcp
```

3. Chat. The model will automatically use tools when needed:

```
you> what files are in /tmp?
  → Calling list_directory {"path": "/tmp"}
  ← 342 chars

Here are the files in /tmp:
- report.csv
- debug.log
...
```

## Usage

```bash
# Interactive chat (default)
ollamcp

# Single prompt
ollamcp -p "list files in /tmp"

# Use a specific model
ollamcp -m llama3.1:8b

# Custom config path
ollamcp -c ~/my-config.json

# Different Ollama host
ollamcp --host http://192.168.1.100:11434

# List available models
ollamcp --list-models

# Verbose logging
ollamcp -v
```

## Commands (in chat)

| Command | Action |
|---------|--------|
| `/tools` | List all available tools |
| `/model NAME` | Switch Ollama model |
| `/clear` | Clear conversation history |
| `/quit` | Exit |

## Config

The config file (`ollamcp.json`) uses the same MCP server format as Claude Code:

```json
{
  "model": "qwen2.5:7b",
  "ollamaHost": "http://localhost:11434",
  "systemPrompt": "You are a helpful assistant.",
  "mcpServers": {
    "server-name": {
      "command": "command-to-run",
      "args": ["arg1", "arg2"],
      "env": { "KEY": "value" }
    }
  }
}
```

Config is loaded from (in order):
1. Path passed via `-c`
2. `ollamcp.json` in current directory
3. `~/.config/ollamcp/config.json`

## Popular MCP Servers

| Server | Install | What it does |
|--------|---------|-------------|
| filesystem | `npx -y @modelcontextprotocol/server-filesystem /path` | Read/write files |
| fetch | `uvx mcp-server-fetch` | Fetch URLs |
| sqlite | `uvx mcp-server-sqlite --db-path db.sqlite` | Query SQLite databases |
| git | `uvx mcp-server-git --repository /path` | Git operations |
| github | `npx -y @modelcontextprotocol/server-github` | GitHub API |
| brave-search | `npx -y @modelcontextprotocol/server-brave-search` | Web search |

See [MCP Servers](https://github.com/modelcontextprotocol/servers) for the full list.

## How It Works

1. Starts configured MCP servers as subprocesses (stdio transport)
2. Collects tool definitions from all servers
3. Converts MCP tool schemas → Ollama tool-calling format
4. On each message: sends to Ollama with tools → if model returns tool calls → executes via MCP → feeds results back → repeats until text response
5. Displays the final response

## Model Recommendations

For best tool-calling performance with Ollama:

- **qwen2.5:7b** — Good balance of speed and tool-calling ability
- **llama3.1:8b** — Solid tool calling, fast
- **mistral:7b** — Decent tool support
- **qwen2.5:32b** — Best tool calling if you have the VRAM

## License

MIT
