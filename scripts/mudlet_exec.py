#!/usr/bin/env python3
"""
Mudlet MCP Remote Execution Client — thin shim.

Canonical client lives in ~/hermes-projects/mudlet-mcp-bridge (shared across
all Mudlet development repos). This shim preserves the historical
`./scripts/mudlet_exec.py` CLI and the `from mudlet_exec import execute_lua,
load_env` import surface used by hotreload.py.
"""

import sys
from pathlib import Path

_BRIDGE = Path.home() / "hermes-projects" / "mudlet-mcp-bridge"
if str(_BRIDGE) not in sys.path:
    sys.path.insert(0, str(_BRIDGE))

from mudlet_mcp import execute_lua, load_env, resolve_url, main  # noqa: E402,F401

__all__ = ["execute_lua", "load_env", "resolve_url", "main"]

if __name__ == "__main__":
    main(start=Path(__file__).resolve().parent.parent)