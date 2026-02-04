"""
Grid Framework - Base Adapter

All backend adapters inherit from BaseAdapter. Methods decorated with
@grid_tool are auto-discovered and registered as LLM-callable tools.
"""

import json
import inspect
import httpx
import asyncio
from abc import ABC, abstractmethod
from typing import Any, Callable
from functools import wraps
from grid.core.config import BackendConfig


def grid_tool(
    name: str | None = None,
    description: str = "",
    category: str = "general",
):
    """Decorator that marks an adapter method as a callable tool.

    Usage:
        @grid_tool(description="List all storage pools")
        async def list_pools(self) -> dict:
            ...
    """
    def decorator(func: Callable):
        func._grid_tool = True
        func._tool_name = name or func.__name__
        func._tool_description = description or (func.__doc__ or "").strip()
        func._tool_category = category

        sig = inspect.signature(func)
        params = {}
        required = []
        for pname, param in sig.parameters.items():
            if pname == "self":
                continue
            p_type = "string"
            ann = param.annotation
            if ann == int:
                p_type = "integer"
            elif ann == float:
                p_type = "number"
            elif ann == bool:
                p_type = "boolean"
            elif ann == list:
                p_type = "array"
            elif ann == dict:
                p_type = "object"

            params[pname] = {"type": p_type}

            if func.__doc__:
                for line in func.__doc__.split("\n"):
                    line = line.strip()
                    if line.startswith(f"{pname}:"):
                        params[pname]["description"] = line.split(":", 1)[1].strip()

            if param.default is inspect.Parameter.empty:
                required.append(pname)

        func._tool_parameters = {
            "type": "object",
            "properties": params,
            "required": required,
        }

        @wraps(func)
        async def wrapper(*args, **kwargs):
            if asyncio.iscoroutinefunction(func):
                return await func(*args, **kwargs)
            return func(*args, **kwargs)

        for attr in ("_grid_tool", "_tool_name", "_tool_description",
                      "_tool_category", "_tool_parameters"):
            setattr(wrapper, attr, getattr(func, attr))

        return wrapper
    return decorator


class BaseAdapter(ABC):
    """Base class for all Grid backend adapters."""

    def __init__(self, config: BackendConfig):
        self.config = config
        self.client: httpx.AsyncClient | None = None
        self._connected = False

    async def initialize(self):
        headers = {}
        auth = None

        if self.config.auth_type == "api_key":
            key = self.config.credentials.get("api_key", "")
            header_name = self.config.credentials.get("header_name", "Authorization")
            header_prefix = self.config.credentials.get("header_prefix", "Bearer")
            if key:
                headers[header_name] = f"{header_prefix} {key}"

        elif self.config.auth_type == "basic":
            auth = httpx.BasicAuth(
                username=self.config.credentials.get("username", ""),
                password=self.config.credentials.get("password", ""),
            )

        elif self.config.auth_type == "bearer":
            token = self.config.credentials.get("token", "")
            headers["Authorization"] = f"Bearer {token}"

        self.client = httpx.AsyncClient(
            base_url=self.config.base_url,
            headers=headers,
            auth=auth,
            verify=self.config.verify_ssl,
            timeout=self.config.timeout,
        )

    async def shutdown(self):
        if self.client:
            await self.client.aclose()

    @abstractmethod
    async def health_check(self) -> bool:
        ...

    @abstractmethod
    def adapter_name(self) -> str:
        ...

    def get_tools(self) -> list[dict]:
        tools = []
        for attr_name in dir(self):
            attr = getattr(self, attr_name, None)
            if callable(attr) and getattr(attr, "_grid_tool", False):
                tools.append({
                    "type": "function",
                    "function": {
                        "name": attr._tool_name,
                        "description": attr._tool_description,
                        "parameters": attr._tool_parameters,
                    }
                })
        return tools

    def get_tool_map(self) -> dict[str, Callable]:
        tool_map = {}
        for attr_name in dir(self):
            attr = getattr(self, attr_name, None)
            if callable(attr) and getattr(attr, "_grid_tool", False):
                tool_map[attr._tool_name] = attr
        return tool_map

    async def _get(self, path: str, **kwargs) -> dict:
        resp = await self.client.get(path, **kwargs)
        resp.raise_for_status()
        return resp.json()

    async def _post(self, path: str, **kwargs) -> dict:
        resp = await self.client.post(path, **kwargs)
        resp.raise_for_status()
        return resp.json()

    async def _put(self, path: str, **kwargs) -> dict:
        resp = await self.client.put(path, **kwargs)
        resp.raise_for_status()
        return resp.json()

    async def _delete(self, path: str, **kwargs) -> dict:
        resp = await self.client.delete(path, **kwargs)
        resp.raise_for_status()
        return resp.json()
