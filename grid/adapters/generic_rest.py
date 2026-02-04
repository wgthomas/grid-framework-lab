"""
Grid Framework - Generic REST Adapter

A universal adapter for any REST API. Tools are defined in the config
file rather than in code — useful for quick prototyping or APIs that
don't have a dedicated adapter yet.

Config example:
    backend:
      adapter: generic_rest
      base_url: https://api.example.com
      auth_type: bearer
      credentials:
        token: "xxx"
      extra:
        endpoints:
          - name: list_items
            method: GET
            path: /api/v1/items
            description: "List all items"
          - name: create_item
            method: POST
            path: /api/v1/items
            description: "Create an item"
            body_params: ["name", "description", "category"]
          - name: get_item
            method: GET
            path: /api/v1/items/{item_id}
            description: "Get item by ID"
            path_params: ["item_id"]
"""

import json
from grid.adapters.base import BaseAdapter, grid_tool
from grid.core.config import BackendConfig
from grid.tools.registry import register_adapter


class GenericRESTAdapter(BaseAdapter):
    """Dynamic adapter that creates tools from config-defined endpoints."""

    def adapter_name(self) -> str:
        return self.config.extra.get("display_name", "REST API")

    async def health_check(self) -> bool:
        health_path = self.config.extra.get("health_endpoint", "/")
        try:
            resp = await self.client.get(health_path)
            return resp.status_code < 500
        except Exception:
            return False

    async def initialize(self):
        await super().initialize()
        self._dynamic_tools = []
        self._dynamic_tool_map = {}

        for ep in self.config.extra.get("endpoints", []):
            name = ep["name"]
            method = ep.get("method", "GET").upper()
            path = ep["path"]
            desc = ep.get("description", f"{method} {path}")
            path_params = ep.get("path_params", [])
            query_params = ep.get("query_params", [])
            body_params = ep.get("body_params", [])

            all_params = path_params + query_params + body_params
            props = {p: {"type": "string"} for p in all_params}

            tool_schema = {
                "type": "function",
                "function": {
                    "name": name,
                    "description": desc,
                    "parameters": {
                        "type": "object",
                        "properties": props,
                        "required": path_params,
                    }
                }
            }
            self._dynamic_tools.append(tool_schema)

            # Create a closure for the API call
            async def make_call(
                _method=method, _path=path,
                _path_params=path_params, _query_params=query_params,
                _body_params=body_params, **kwargs
            ):
                url = _path
                for pp in _path_params:
                    url = url.replace(f"{{{pp}}}", str(kwargs.get(pp, "")))

                qp = {k: kwargs[k] for k in _query_params if k in kwargs}
                bp = {k: kwargs[k] for k in _body_params if k in kwargs}

                if _method == "GET":
                    resp = await self.client.get(url, params=qp)
                elif _method == "POST":
                    resp = await self.client.post(url, json=bp, params=qp)
                elif _method == "PUT":
                    resp = await self.client.put(url, json=bp, params=qp)
                elif _method == "DELETE":
                    resp = await self.client.delete(url, params=qp)
                else:
                    return {"error": f"Unsupported method: {_method}"}

                try:
                    return resp.json()
                except Exception:
                    return {"status": resp.status_code, "body": resp.text[:500]}

            self._dynamic_tool_map[name] = make_call

    def get_tools(self) -> list[dict]:
        # Combine any @grid_tool decorated methods with dynamic endpoints
        base_tools = super().get_tools()
        return base_tools + self._dynamic_tools

    def get_tool_map(self) -> dict:
        base_map = super().get_tool_map()
        base_map.update(self._dynamic_tool_map)
        return base_map


register_adapter("generic_rest", GenericRESTAdapter)
register_adapter("rest", GenericRESTAdapter)
