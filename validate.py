#!/usr/bin/env python3
"""
Grid Framework Lab — Setup Validator

Run this after unpacking on the lab machine to verify everything works.

Usage:
    python validate.py              # Full validation
    python validate.py --quick      # Just check imports
"""

import sys
import os
import importlib


def check(label: str, test_fn) -> bool:
    try:
        result = test_fn()
        status = "✅" if result else "⚠️ "
        print(f"  {status} {label}")
        return bool(result)
    except Exception as e:
        print(f"  ❌ {label}: {e}")
        return False


def validate():
    print("\n╔══════════════════════════════════════════════╗")
    print("║  Grid Framework Lab — Validation             ║")
    print("╚══════════════════════════════════════════════╝\n")

    ok = True

    # Python version
    print("📋 Environment:")
    v = sys.version_info
    ok &= check(f"Python {v.major}.{v.minor}.{v.micro}", lambda: v.major == 3 and v.minor >= 10)

    # Core dependencies
    print("\n📦 Dependencies:")
    for pkg in ["gradio", "httpx", "yaml", "asyncio"]:
        ok &= check(f"import {pkg}", lambda p=pkg: importlib.import_module(p))

    # Framework imports
    print("\n🔧 Framework:")
    ok &= check("grid.core.config", lambda: importlib.import_module("grid.core.config"))
    ok &= check("grid.core.llm", lambda: importlib.import_module("grid.core.llm"))
    ok &= check("grid.core.agent", lambda: importlib.import_module("grid.core.agent"))
    ok &= check("grid.core.ui", lambda: importlib.import_module("grid.core.ui"))
    ok &= check("grid.adapters.base", lambda: importlib.import_module("grid.adapters.base"))

    # Adapter registration
    print("\n🔌 Adapters:")
    from grid.tools.registry import load_builtin_adapters, list_adapters
    load_builtin_adapters()
    adapters = list_adapters()
    ok &= check(f"Registered adapters: {', '.join(adapters)}", lambda: len(adapters) >= 2)

    # Adapter tool counts
    from grid.tools.registry import get_adapter_class
    from grid.core.config import BackendConfig
    for name in adapters:
        if name in ("generic_rest", "rest"):
            continue
        try:
            cls = get_adapter_class(name)
            cfg = BackendConfig(adapter=name, base_url="http://test", auth_type="none", credentials={})
            inst = cls(cfg)
            tools = inst.get_tools()
            ok &= check(f"  {name}: {len(tools)} tools", lambda t=tools: len(t) > 0)
        except Exception as e:
            print(f"  ⚠️  {name}: could not load — {e}")

    # Config files
    print("\n📄 Configs:")
    configs_dir = os.path.join(os.path.dirname(__file__), "configs")
    for f in sorted(os.listdir(configs_dir)):
        if f.endswith(".yaml"):
            ok &= check(f"configs/{f}", lambda p=os.path.join(configs_dir, f): os.path.getsize(p) > 0)

    # Bake tool
    print("\n🍞 Baker:")
    ok &= check("bake.py exists", lambda: os.path.isfile(
        os.path.join(os.path.dirname(__file__), "bake.py")))

    # Summary
    print("\n" + "═" * 50)
    if ok:
        print("  ✅ All checks passed. Ready to bake agents.")
    else:
        print("  ⚠️  Some checks failed. Review output above.")
    print()

    if "--quick" not in sys.argv:
        # Test config loading
        print("📋 Config validation:")
        from grid.core.config import GridConfig
        for f in sorted(os.listdir(configs_dir)):
            if f.endswith(".yaml"):
                try:
                    cfg = GridConfig.from_yaml(os.path.join(configs_dir, f))
                    ok &= check(f"  {f} → {cfg.identity.name} ({cfg.backend.adapter})", lambda: True)
                except Exception as e:
                    print(f"  ❌ {f}: {e}")
                    ok = False
        print()

    return ok


if __name__ == "__main__":
    success = validate()
    sys.exit(0 if success else 1)
