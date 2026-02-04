"""
Grid Framework Lab Edition — Entry Point

Usage:
    python main.py --config configs/confluence.yaml    # Run Atlas
    python main.py --config configs/sharepoint.yaml    # Run Bastion
    python main.py --config configs/your_agent.yaml    # Run a baked agent
    python main.py --list-adapters                     # Show adapters
    python main.py --list-tools -c configs/confluence.yaml
    python main.py --bake                              # Launch agent baker
"""

import os
import sys
import asyncio
import argparse
import subprocess

from grid.core.config import GridConfig
from grid.core.agent import GridAgent
from grid.core.ui import build_ui
from grid.tools.registry import load_builtin_adapters, get_adapter_class, list_adapters


def parse_args():
    parser = argparse.ArgumentParser(description="Grid Framework Lab — Agent Factory")
    parser.add_argument("--config", "-c", default=os.environ.get("GRID_CONFIG", "config.yaml"),
                        help="Path to agent config YAML (default: config.yaml or GRID_CONFIG env)")
    parser.add_argument("--port", "-p", type=int, default=None,
                        help="Override the UI port from config")
    parser.add_argument("--list-adapters", action="store_true",
                        help="List all registered adapters and exit")
    parser.add_argument("--list-tools", action="store_true",
                        help="List tools for the configured adapter and exit")
    parser.add_argument("--share", action="store_true",
                        help="Create a public Gradio share link")
    parser.add_argument("--bake", nargs="?", const="interactive", metavar="MODE",
                        help="Launch agent baker (modes: interactive, --from-rest, --from-template adapter)")
    return parser.parse_args()


async def main():
    load_builtin_adapters()
    args = parse_args()

    if args.list_adapters:
        print("Registered adapters:")
        for name in list_adapters():
            print(f"  • {name}")
        return

    if args.bake:
        # Delegate to bake.py
        bake_script = os.path.join(os.path.dirname(__file__), "bake.py")
        bake_args = [sys.executable, bake_script]
        if args.bake == "rest":
            bake_args.append("--from-rest")
        elif args.bake == "adapter":
            bake_args.extend(["--from-template", "adapter"])
        elif args.bake == "list":
            bake_args.append("--list")
        os.execv(sys.executable, bake_args)
        return

    # Load config
    config = GridConfig.from_yaml(args.config)
    if args.port:
        config.ui.port = args.port
    if args.share:
        config.ui.share = True

    # Instantiate adapter
    AdapterClass = get_adapter_class(config.backend.adapter)
    adapter = AdapterClass(config.backend)

    if args.list_tools:
        await adapter.initialize()
        tools = adapter.get_tools()
        print(f"Tools for {adapter.adapter_name()} ({len(tools)}):")
        for t in tools:
            fn = t["function"]
            params = fn.get("parameters", {}).get("properties", {})
            pnames = ", ".join(params.keys())
            print(f"  🔧 {fn['name']}({pnames})")
            if fn.get("description"):
                print(f"     {fn['description'][:80]}")
        await adapter.shutdown()
        return

    # Create agent
    agent = GridAgent(config, adapter)
    await agent.initialize()

    print(f"""
╔══════════════════════════════════════════════════════════════╗
║  {config.ui.logo_emoji} {config.ui.title:<55} ║
║  Adapter: {adapter.adapter_name():<49} ║
║  LLM:     {config.llm.endpoint:<49} ║
║  Model:   {config.llm.model:<49} ║
║  Tools:   {len(agent.tools):<49} ║
║  Port:    {config.ui.port:<49} ║
╚══════════════════════════════════════════════════════════════╝
""")

    # Build and launch UI
    app = build_ui(config, agent)
    app.queue()
    app.launch(
        server_name="0.0.0.0",
        server_port=config.ui.port,
        share=config.ui.share,
        show_error=True,
    )


if __name__ == "__main__":
    asyncio.run(main())
