"""CLI entry point for ollamcp."""

import argparse
import asyncio
import sys

from rich.console import Console

from .config import load_config, DEFAULT_MODEL, DEFAULT_OLLAMA_HOST

console = Console()


def main():
    parser = argparse.ArgumentParser(
        prog="ollamcp",
        description="Bridge Ollama models to MCP tool servers",
    )
    parser.add_argument(
        "-c", "--config",
        help="Path to config file (default: ollamcp.json or ~/.config/ollamcp/config.json)",
    )
    parser.add_argument(
        "-m", "--model",
        help=f"Ollama model to use (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--host",
        help=f"Ollama host URL (default: {DEFAULT_OLLAMA_HOST})",
    )
    parser.add_argument(
        "-p", "--prompt",
        help="Single prompt (non-interactive mode)",
    )
    parser.add_argument(
        "--list-models",
        action="store_true",
        help="List available Ollama models and exit",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )

    args = parser.parse_args()

    if args.verbose:
        import logging
        logging.basicConfig(level=logging.DEBUG)

    # Load config
    try:
        config = load_config(args.config)
    except FileNotFoundError as e:
        console.print(f"[red]{e}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Config error: {e}[/red]")
        sys.exit(1)

    # CLI overrides
    if args.model:
        config.model = args.model
    if args.host:
        config.ollama_host = args.host

    if args.list_models:
        asyncio.run(_list_models(config))
        return

    from .bridge import run_interactive, run_single

    if args.prompt:
        asyncio.run(run_single(config, args.prompt))
    else:
        asyncio.run(run_interactive(config))


async def _list_models(config):
    from .ollama import OllamaClient
    client = OllamaClient(config.ollama_host, config.model)
    try:
        models = await client.list_models()
        if models:
            for m in models:
                console.print(f"  {m}")
        else:
            console.print("[yellow]No models found or cannot connect to Ollama.[/yellow]")
    finally:
        await client.close()


if __name__ == "__main__":
    main()
