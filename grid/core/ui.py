"""
Grid Framework - Gradio UI Builder

Dynamically builds a Gradio interface based on the agent configuration.
Includes a chat panel, status sidebar, and tool inventory.
"""

import asyncio
import httpx
import socket
import gradio as gr
from typing import Any
from grid.core.config import GridConfig, StatusCheck
from grid.core.agent import GridAgent


async def check_http(url: str, timeout: int = 5) -> bool:
    try:
        async with httpx.AsyncClient(verify=False, timeout=timeout) as c:
            resp = await c.get(url)
            return resp.status_code < 500
    except Exception:
        return False


async def check_tcp(host: str, port: int, timeout: int = 5) -> bool:
    try:
        loop = asyncio.get_event_loop()
        fut = asyncio.open_connection(host, port)
        _, writer = await asyncio.wait_for(fut, timeout=timeout)
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False


async def run_status_checks(config: GridConfig, agent: GridAgent) -> str:
    """Run all configured status checks and return formatted results."""
    lines = []

    # LLM check
    llm_ok = await agent.llm.health_check()
    llm_icon = "🟢" if llm_ok else "🔴"
    lines.append(f"{llm_icon} **LLM** — {config.llm.endpoint}")

    # Backend check
    try:
        backend_ok = await agent.adapter.health_check()
    except Exception:
        backend_ok = False
    be_icon = "🟢" if backend_ok else "🔴"
    lines.append(f"{be_icon} **{agent.adapter.adapter_name()}** — {config.backend.base_url}")

    # Additional status checks from config
    for sc in config.ui.status_checks:
        ok = False
        if sc.check_type == "http":
            ok = await check_http(sc.target, sc.timeout)
        elif sc.check_type == "tcp":
            parts = sc.target.split(":")
            if len(parts) == 2:
                ok = await check_tcp(parts[0], int(parts[1]), sc.timeout)
        icon = "🟢" if ok else "🔴"
        label = sc.label or sc.name
        lines.append(f"{icon} **{label}** — {sc.target}")

    return "\n\n".join(lines)


def get_tool_inventory(agent: GridAgent) -> str:
    """Return a formatted list of available tools."""
    if not agent.tools:
        return "_No tools registered._"

    lines = []
    for t in agent.tools:
        fn = t["function"]
        name = fn["name"]
        desc = fn.get("description", "")[:80]
        params = fn.get("parameters", {}).get("properties", {})
        param_names = ", ".join(params.keys()) if params else "none"
        lines.append(f"🔧 **{name}**({param_names})\n_{desc}_")

    return "\n\n".join(lines)


def build_ui(config: GridConfig, agent: GridAgent) -> gr.Blocks:
    """Build the Gradio interface from config."""

    with gr.Blocks(
        title=config.ui.title,
        theme=getattr(gr.themes, config.ui.theme.capitalize(), gr.themes.Soft)(),
    ) as app:

        # Header
        gr.Markdown(f"# {config.ui.logo_emoji} {config.ui.title}")
        if config.ui.description:
            gr.Markdown(config.ui.description)

        with gr.Row():
            # Main chat column
            with gr.Column(scale=3):
                chatbot = gr.Chatbot(
                    value=[[None, config.identity.greeting]],
                    height=550,
                    show_label=False,
                    bubble_full_width=False,
                )
                with gr.Row():
                    msg_input = gr.Textbox(
                        placeholder=f"Ask {config.identity.name} anything...",
                        show_label=False,
                        scale=6,
                        container=False,
                    )
                    send_btn = gr.Button("Send", variant="primary", scale=1)
                    clear_btn = gr.Button("Clear", scale=1)

            # Status sidebar
            with gr.Column(scale=1):
                status_md = gr.Markdown("_Checking connections..._", label="Status")
                refresh_btn = gr.Button("🔄 Refresh Status", size="sm")
                gr.Markdown("---")
                gr.Markdown("### Tool Inventory")
                tools_md = gr.Markdown(get_tool_inventory(agent))

        # ── Event handlers ──

        async def handle_message(message: str, history: list):
            if not message.strip():
                yield history, ""
                return

            history = history + [[message, None]]
            yield history, ""

            response_parts = []
            tool_log = []

            async for event in agent.chat(message):
                if event["type"] == "thinking":
                    history[-1][1] = "🤔 _Thinking..._"
                    yield history, ""

                elif event["type"] == "tool_call":
                    name = event["name"]
                    tool_log.append(f"⚡ Calling `{name}`...")
                    history[-1][1] = "\n".join(tool_log)
                    yield history, ""

                elif event["type"] == "tool_result":
                    name = event["name"]
                    # Replace last tool_log entry with result summary
                    result_preview = event["result"][:200]
                    tool_log[-1] = f"✅ `{name}` returned"
                    history[-1][1] = "\n".join(tool_log)
                    yield history, ""

                elif event["type"] == "response":
                    # Show final answer (include tool log if tools were called)
                    if tool_log:
                        prefix = "\n".join(tool_log) + "\n\n---\n\n"
                    else:
                        prefix = ""
                    history[-1][1] = prefix + event["content"]
                    yield history, ""

                elif event["type"] == "error":
                    history[-1][1] = f"❌ {event['message']}"
                    yield history, ""

        def clear_chat():
            agent.reset_conversation()
            return [[None, config.identity.greeting]], ""

        async def refresh_status():
            return await run_status_checks(config, agent)

        # Wire up events
        msg_input.submit(
            handle_message,
            inputs=[msg_input, chatbot],
            outputs=[chatbot, msg_input],
        )
        send_btn.click(
            handle_message,
            inputs=[msg_input, chatbot],
            outputs=[chatbot, msg_input],
        )
        clear_btn.click(clear_chat, outputs=[chatbot, msg_input])
        refresh_btn.click(refresh_status, outputs=[status_md])

        # Initial status check on load
        app.load(refresh_status, outputs=[status_md])

    return app
