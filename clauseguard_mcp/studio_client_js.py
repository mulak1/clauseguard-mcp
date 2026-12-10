"""Client-side interactive workflow script for ClauseGuard MCP Web Desk."""

from __future__ import annotations

from clauseguard_mcp.studio_client_core import STUDIO_CLIENT_CORE_JS
from clauseguard_mcp.studio_client_tools import STUDIO_CLIENT_TOOLS_JS

STUDIO_CLIENT_JS = STUDIO_CLIENT_CORE_JS + "\n" + STUDIO_CLIENT_TOOLS_JS
