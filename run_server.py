#!/usr/bin/env python
"""Entry point for Chatwoot MCP Server."""

from server import mcp

# OpenClaw/T.I CONNECT safety filter: expose only approved Chatwoot MCP tools to Mimi.
# Keep outbound messaging and DB/query tools out of the MCP surface.
ALLOWED_TOOLS = {
    "update_conversation",
    "create_label",
    "list_labels",
    "update_contact",
    "get_conversation",
    "get_conversation_messages",
    "list_conversations",
    "get_contact",
    "search_contacts",
    "list_inboxes",
    "list_custom_attributes",
    "assign_conversation",
    "send_attachment",
    "enviar_boleto_anexo",
    "filter_conversations",
    "list_teams",
    "add_private_note",
    "mover_pipeline",
}


def apply_tool_filter() -> None:
    manager = getattr(mcp, "_tool_manager", None)
    tools = getattr(manager, "_tools", None)
    if isinstance(tools, dict):
        for name in list(tools):
            if name not in ALLOWED_TOOLS:
                mcp.remove_tool(name)


if __name__ == "__main__":
    apply_tool_filter()
    mcp.run(transport="stdio")
