"""
Grid Framework - Agent Core

The agent loop: receive user message, call LLM, execute tools,
return results, repeat until the LLM produces a final text response.
"""

import json
import traceback
from typing import Any, AsyncGenerator
from grid.core.config import GridConfig
from grid.core.llm import LLMClient
from grid.adapters.base import BaseAdapter


class GridAgent:
    """The main agent that coordinates LLM inference and tool execution."""

    def __init__(self, config: GridConfig, adapter: BaseAdapter):
        self.config = config
        self.adapter = adapter
        self.llm = LLMClient(config.llm)
        self.tools = adapter.get_tools()
        self.tool_map = adapter.get_tool_map()
        self.conversation: list[dict] = []
        self.system_prompt = config.build_system_prompt()

        # Apply tool filtering
        if config.enabled_tools:
            self.tools = [
                t for t in self.tools
                if t["function"]["name"] in config.enabled_tools
            ]
        if config.disabled_tools:
            self.tools = [
                t for t in self.tools
                if t["function"]["name"] not in config.disabled_tools
            ]

        # Filter tool_map to match
        active_names = {t["function"]["name"] for t in self.tools}
        self.tool_map = {k: v for k, v in self.tool_map.items() if k in active_names}

    async def initialize(self):
        await self.llm.initialize()
        await self.adapter.initialize()

    async def shutdown(self):
        await self.llm.shutdown()
        await self.adapter.shutdown()

    def reset_conversation(self):
        self.conversation = []

    def _build_messages(self, user_message: str | None = None) -> list[dict]:
        """Build the full message list for the LLM."""
        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.extend(self.conversation)
        if user_message:
            messages.append({"role": "user", "content": user_message})
        return messages

    async def _execute_tool(self, name: str, arguments: dict) -> str:
        """Execute a tool and return the result as a string."""
        func = self.tool_map.get(name)
        if not func:
            return json.dumps({"error": f"Unknown tool: {name}"})

        try:
            result = await func(**arguments)
            if isinstance(result, dict) or isinstance(result, list):
                return json.dumps(result, indent=2, default=str)
            return str(result)
        except Exception as e:
            return json.dumps({
                "error": str(e),
                "traceback": traceback.format_exc(),
            })

    async def chat(self, user_message: str) -> AsyncGenerator[dict, None]:
        """Process a user message through the agent loop.

        Yields status updates as dicts:
            {"type": "thinking"}                    - LLM is processing
            {"type": "tool_call", "name": ..., "args": ...}  - calling a tool
            {"type": "tool_result", "name": ..., "result": ...}
            {"type": "response", "content": ...}    - final text response
            {"type": "error", "message": ...}       - something broke
        """
        self.conversation.append({"role": "user", "content": user_message})

        max_iterations = 10
        for iteration in range(max_iterations):
            yield {"type": "thinking"}

            try:
                messages = self._build_messages()
                completion = await self.llm.chat(messages, tools=self.tools or None)
                result = self.llm.extract_response(completion)
            except Exception as e:
                yield {"type": "error", "message": f"LLM error: {e}"}
                return

            # If the LLM wants to call tools
            if result["tool_calls"]:
                # Add the assistant message with tool calls to conversation
                self.conversation.append(result["raw_message"])

                for tc in result["tool_calls"]:
                    func_name = tc["function"]["name"]
                    try:
                        func_args = json.loads(tc["function"]["arguments"])
                    except json.JSONDecodeError:
                        func_args = {}

                    yield {"type": "tool_call", "name": func_name, "args": func_args}

                    tool_result = await self._execute_tool(func_name, func_args)

                    yield {"type": "tool_result", "name": func_name, "result": tool_result}

                    self.conversation.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": tool_result,
                    })

                # Loop again — LLM may want to call more tools or produce final answer
                continue

            # No tool calls — this is the final text response
            content = result["content"] or ""
            self.conversation.append({"role": "assistant", "content": content})
            yield {"type": "response", "content": content}
            return

        yield {"type": "error", "message": "Max tool iterations reached (10)"}
