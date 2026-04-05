#!/usr/bin/env python
"""Entry point for Chatwoot MCP Server."""

from server import mcp

if __name__ == "__main__":
    mcp.run(transport="stdio")
