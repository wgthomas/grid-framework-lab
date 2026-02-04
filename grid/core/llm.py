"""
Grid Framework - LLM Client

OpenAI-compatible client that supports tool calling.
Works with LM Studio, Ollama, vLLM, OpenAI, etc.
"""

import json
import httpx
from typing import Any
from grid.core.config import LLMConfig


class LLMClient:
    """Async OpenAI-compatible chat completion client with tool support."""

    def __init__(self, config: LLMConfig):
        self.config = config
        self.client: httpx.AsyncClient | None = None

    async def initialize(self):
        self.client = httpx.AsyncClient(
            base_url=self.config.endpoint,
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            timeout=120.0,
        )

    async def shutdown(self):
        if self.client:
            await self.client.aclose()

    async def health_check(self) -> bool:
        try:
            resp = await self.client.get("/models", timeout=5.0)
            return resp.status_code == 200
        except Exception:
            return False

    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        tool_choice: str = "auto",
    ) -> dict:
        """Send a chat completion request.

        Returns the raw response dict from the API.
        """
        payload = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }

        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice

        resp = await self.client.post("/chat/completions", json=payload)
        resp.raise_for_status()
        return resp.json()

    def extract_response(self, completion: dict) -> dict:
        """Extract the assistant message from a completion response.

        Returns:
            {
                "content": str | None,
                "tool_calls": list[dict] | None,
                "finish_reason": str,
            }
        """
        choice = completion["choices"][0]
        msg = choice["message"]
        return {
            "content": msg.get("content"),
            "tool_calls": msg.get("tool_calls"),
            "finish_reason": choice.get("finish_reason", "stop"),
            "raw_message": msg,
        }
