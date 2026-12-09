"""MCP server for the e-Boekhouden Dutch accounting API."""

from eboekhouden_mcp._version import __version__
from eboekhouden_mcp.config import MCPConfig
from eboekhouden_mcp.server import create_server

__all__ = ["MCPConfig", "__version__", "create_server"]
