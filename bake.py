#!/usr/bin/env python3
"""
Grid Framework — Bake Tool

Interactive scaffolding for creating new agents.

Usage:
    python bake.py                          # Interactive wizard
    python bake.py --from-rest              # Quick REST API agent (config only, no code)
    python bake.py --from-template adapter  # Full adapter with Python code
    python bake.py --list                   # Show existing agents
"""

import os
import sys
import argparse
import textwrap
from pathlib import Path

BASE_DIR = Path(__file__).parent
CONFIGS_DIR = BASE_DIR / "configs"
ADAPTERS_DIR = BASE_DIR / "grid" / "adapters"
TEMPLATES_DIR = BASE_DIR / "templates"


def slugify(text: str) -> str:
    return text.lower().replace(" ", "_").replace("-", "_")


def prompt(question: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    answer = input(f"  {question}{suffix}: ").strip()
    return answer or default


def prompt_choice(question: str, options: list[str]) -> str:
    print(f"  {question}")
    for i, opt in enumerate(options, 1):
        print(f"    {i}) {opt}")
    while True:
        choice = input("  Choice: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(options):
            return options[int(choice) - 1]
        print(f"  Please enter 1-{len(options)}")


def list_agents():
    """Show all configured agents."""
    print("\n📋 Configured Agents:")
    print("─" * 50)
    for f in sorted(CONFIGS_DIR.glob("*.yaml")):
        # Quick parse for name and adapter
        lines = f.read_text().split("\n")
        name = adapter = port = "?"
        for line in lines:
            line = line.strip()
            if line.startswith("name:"):
                name = line.split(":", 1)[1].strip().strip('"')
            if line.startswith("adapter:"):
                adapter = line.split(":", 1)[1].strip()
            if line.startswith("port:"):
                port = line.split(":", 1)[1].strip()
        print(f"  {f.stem:<20s}  {name:<15s}  adapter={adapter:<15s}  port={port}")

    print("\n📦 Registered Adapters:")
    print("─" * 50)
    for f in sorted(ADAPTERS_DIR.glob("*.py")):
        if f.name.startswith("_") or f.stem == "base":
            continue
        print(f"  {f.stem}")
    print()


def bake_rest_agent():
    """Create a config-only agent using the generic REST adapter."""
    print("\n🍞 Bake a REST API Agent (no code required)")
    print("═" * 50)

    name = prompt("Agent name", "MyAgent")
    slug = slugify(name)
    role = prompt("What does this agent do?", f"Manages {name} resources")
    base_url = prompt("API base URL", "http://localhost:8080")
    auth = prompt_choice("Authentication type?", ["none", "api_key", "basic", "bearer"])

    port = prompt("UI port", "7870")
    emoji = prompt("Logo emoji", "🔧")

    # Collect endpoints
    print("\n  Now define API endpoints. Type 'done' when finished.\n")
    endpoints = []
    while True:
        ep_name = prompt("  Endpoint name (or 'done')")
        if ep_name.lower() == "done":
            break
        method = prompt_choice("  HTTP method?", ["GET", "POST", "PUT", "DELETE"])
        path = prompt("  URL path", "/api/v1/resource")
        desc = prompt("  Description", f"{method} {path}")

        ep = {"name": slugify(ep_name), "method": method, "path": path, "description": desc}

        if "{" in path:
            # Extract path params
            import re
            path_params = re.findall(r"\{(\w+)\}", path)
            ep["path_params"] = path_params
            print(f"    Auto-detected path params: {path_params}")

        if method in ("POST", "PUT"):
            body = prompt("  Body params (comma-separated)", "")
            if body:
                ep["body_params"] = [p.strip() for p in body.split(",")]

        query = prompt("  Query params (comma-separated, optional)", "")
        if query:
            ep["query_params"] = [p.strip() for p in query.split(",")]

        endpoints.append(ep)
        print(f"    ✅ Added {ep_name}\n")

    # Build credentials block
    creds = {}
    if auth == "api_key":
        creds = {
            "api_key": f"${{{slug.upper()}_API_KEY}}",
            "header_name": prompt("  API key header name", "Authorization"),
            "header_prefix": prompt("  Header prefix", "Bearer"),
        }
    elif auth == "basic":
        creds = {
            "username": f"${{{slug.upper()}_USERNAME}}",
            "password": f"${{{slug.upper()}_PASSWORD}}",
        }
    elif auth == "bearer":
        creds = {"token": f"${{{slug.upper()}_TOKEN}}"}

    # Format endpoints as YAML
    ep_yaml = ""
    for ep in endpoints:
        ep_yaml += f"\n          - name: {ep['name']}\n"
        ep_yaml += f"            method: {ep['method']}\n"
        ep_yaml += f"            path: {ep['path']}\n"
        ep_yaml += f"            description: \"{ep['description']}\"\n"
        if ep.get("path_params"):
            ep_yaml += f"            path_params: {ep['path_params']}\n"
        if ep.get("body_params"):
            ep_yaml += f"            body_params: {ep['body_params']}\n"
        if ep.get("query_params"):
            ep_yaml += f"            query_params: {ep['query_params']}\n"

    # Format credentials YAML
    creds_yaml = ""
    for k, v in creds.items():
        creds_yaml += f"    {k}: \"{v}\"\n"

    config = textwrap.dedent(f"""\
    # ============================================================
    # Grid Agent Configuration — {name}
    # ============================================================
    # Baked with: python bake.py --from-rest
    
    identity:
      name: "{name}"
      role: "{role}"
      greeting: "{name} online. Ready to help."
      system_prompt: |
        You are {name}, an AI assistant that {role.lower()}.
        Use the available tools to fulfill user requests.
        Be concise and helpful. Confirm destructive actions.
      personality: "Helpful and focused."
    
    llm:
      endpoint: "http://localhost:1234/v1"
      model: "default"
      temperature: 0.5
      max_tokens: 4096
    
    backend:
      adapter: generic_rest
      base_url: "{base_url}"
      auth_type: {auth}
      credentials:
    {creds_yaml}  verify_ssl: false
      timeout: 30
      extra:
        display_name: "{name}"
        health_endpoint: "/"
        endpoints:{ep_yaml}
    
    ui:
      title: "{name}"
      description: "{role}"
      theme: "soft"
      port: {port}
      logo_emoji: "{emoji}"
    """)

    config_path = CONFIGS_DIR / f"{slug}.yaml"
    config_path.write_text(config)

    print(f"\n✅ Agent baked!")
    print(f"   Config: {config_path}")
    print(f"   Tools:  {len(endpoints)}")
    print(f"\n   Run it:")
    print(f"   python main.py --config configs/{slug}.yaml")
    print()


def bake_adapter_agent():
    """Create a full adapter with Python code + config."""
    print("\n🍞 Bake a Custom Adapter Agent")
    print("═" * 50)

    name = prompt("Agent name", "MyAgent")
    slug = slugify(name)
    adapter_name = prompt("Adapter identifier (lowercase)", slug)
    role = prompt("What does this agent do?", f"Manages {name} resources")
    base_url = prompt("API base URL", "http://localhost:8080")
    auth = prompt_choice("Authentication type?", ["api_key", "basic", "bearer"])
    port = prompt("UI port", "7870")
    emoji = prompt("Logo emoji", "🔧")
    health_path = prompt("Health check endpoint", "/api/health")

    # Collect tools
    print("\n  Define tools. Type 'done' when finished.\n")
    tools = []
    while True:
        tool_name = prompt("  Tool function name (or 'done')")
        if tool_name.lower() == "done":
            break
        method = prompt_choice("  HTTP method?", ["GET", "POST", "PUT", "DELETE"])
        path = prompt("  API path", "/api/v1/thing")
        desc = prompt("  Description", f"{method} {path}")
        tools.append({"name": slugify(tool_name), "method": method, "path": path, "desc": desc})
        print(f"    ✅ Added {tool_name}\n")

    # Generate adapter Python code
    class_name = "".join(w.capitalize() for w in adapter_name.split("_")) + "Adapter"

    tool_methods = ""
    for t in tools:
        method_call = f"self._{'get' if t['method'] == 'GET' else t['method'].lower()}"
        tool_methods += f"""
    @grid_tool(description="{t['desc']}")
    async def {t['name']}(self) -> dict:
        return await {method_call}("{t['path']}")
"""

    adapter_code = textwrap.dedent(f'''\
    """
    Grid Framework — {name} Adapter
    
    Auto-generated by bake.py. Customize the tool methods below.
    """
    
    from grid.adapters.base import BaseAdapter, grid_tool
    from grid.core.config import BackendConfig
    from grid.tools.registry import register_adapter
    
    
    class {class_name}(BaseAdapter):
    
        def adapter_name(self) -> str:
            return "{name}"
    
        async def health_check(self) -> bool:
            try:
                await self._get("{health_path}")
                return True
            except Exception:
                return False
    {tool_methods}
    
    register_adapter("{adapter_name}", {class_name})
    ''')

    adapter_path = ADAPTERS_DIR / f"{adapter_name}.py"
    adapter_path.write_text(adapter_code)

    # Generate config
    creds_yaml = ""
    if auth == "api_key":
        creds_yaml = f'    api_key: "${{{slug.upper()}_API_KEY}}"'
    elif auth == "basic":
        creds_yaml = f'    username: "${{{slug.upper()}_USERNAME}}"\n    password: "${{{slug.upper()}_PASSWORD}}"'
    elif auth == "bearer":
        creds_yaml = f'    token: "${{{slug.upper()}_TOKEN}}"'

    config = textwrap.dedent(f"""\
    # ============================================================
    # Grid Agent Configuration — {name}
    # ============================================================
    
    identity:
      name: "{name}"
      role: "{role}"
      greeting: "{name} online. Ready to assist."
      system_prompt: |
        You are {name}, an AI assistant that {role.lower()}.
        Use the available tools to fulfill user requests.
        Be concise and helpful.
    
    llm:
      endpoint: "http://localhost:1234/v1"
      model: "default"
      temperature: 0.5
      max_tokens: 4096
    
    backend:
      adapter: {adapter_name}
      base_url: "{base_url}"
      auth_type: {auth}
      credentials:
    {creds_yaml}
      verify_ssl: false
    
    ui:
      title: "{name}"
      description: "{role}"
      theme: "soft"
      port: {port}
      logo_emoji: "{emoji}"
    """)

    config_path = CONFIGS_DIR / f"{slug}.yaml"
    config_path.write_text(config)

    print(f"\n✅ Agent baked!")
    print(f"   Adapter: {adapter_path}")
    print(f"   Config:  {config_path}")
    print(f"   Tools:   {len(tools)} (edit {adapter_path} to add params/logic)")
    print(f"\n   Run it:")
    print(f"   python main.py --config configs/{slug}.yaml")
    print()


def main():
    parser = argparse.ArgumentParser(description="Grid Framework — Agent Baker")
    parser.add_argument("--from-rest", action="store_true",
                        help="Create a config-only REST API agent (no code)")
    parser.add_argument("--from-template", metavar="TYPE", choices=["adapter"],
                        help="Create a full adapter agent with Python code")
    parser.add_argument("--list", action="store_true",
                        help="List existing agents and adapters")
    args = parser.parse_args()

    print("""
╔══════════════════════════════════════════════╗
║  🍞 Grid Framework — Agent Baker            ║
║  Bake your own agent, no oven required.      ║
╚══════════════════════════════════════════════╝""")

    if args.list:
        list_agents()
    elif args.from_rest:
        bake_rest_agent()
    elif args.from_template == "adapter":
        bake_adapter_agent()
    else:
        # Interactive: ask what they want
        choice = prompt_choice(
            "What would you like to bake?",
            [
                "REST API agent (config only, no coding)",
                "Custom adapter agent (Python + config)",
                "List existing agents",
            ]
        )
        if "REST" in choice:
            bake_rest_agent()
        elif "Custom" in choice:
            bake_adapter_agent()
        else:
            list_agents()


if __name__ == "__main__":
    main()
