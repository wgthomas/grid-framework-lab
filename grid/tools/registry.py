"""
Grid Framework - Adapter Registry (Lab Edition)

Maps adapter names to implementation classes.
Includes SharePoint for lab environments.
"""

from typing import Type
from grid.adapters.base import BaseAdapter

_ADAPTER_REGISTRY: dict[str, Type[BaseAdapter]] = {}


def register_adapter(name: str, cls: Type[BaseAdapter]):
    _ADAPTER_REGISTRY[name.lower()] = cls


def get_adapter_class(name: str) -> Type[BaseAdapter]:
    cls = _ADAPTER_REGISTRY.get(name.lower())
    if cls is None:
        available = ", ".join(sorted(_ADAPTER_REGISTRY.keys())) or "none"
        raise ValueError(f"Unknown adapter '{name}'. Available: {available}")
    return cls


def list_adapters() -> list[str]:
    return sorted(_ADAPTER_REGISTRY.keys())


def load_builtin_adapters():
    """Import all built-in adapters to trigger registration."""
    adapter_modules = [
        "confluence", "sharepoint", "generic_rest",
    ]
    for mod in adapter_modules:
        try:
            __import__(f"grid.adapters.{mod}")
        except ImportError as e:
            pass

    # Also try to load any custom adapters in the adapters directory
    import os, importlib, pathlib
    adapters_dir = pathlib.Path(__file__).parent.parent / "adapters"
    for f in adapters_dir.glob("*.py"):
        if f.name.startswith("_") or f.stem == "base":
            continue
        mod_name = f"grid.adapters.{f.stem}"
        if mod_name not in [f"grid.adapters.{m}" for m in adapter_modules]:
            try:
                importlib.import_module(mod_name)
            except ImportError:
                pass
