# Chatwoot MCP Server

MCP (Model Context Protocol) server that connects **Claude Code** (or any MCP client) to a **Chatwoot** instance.

30 tools covering conversations, contacts, messages, inboxes, agents, labels, reports, and direct SQL queries against the Chatwoot database.

---

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/automaziot/chatwoot-mcp-server.git
cd chatwoot-mcp-server
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Get your Chatwoot credentials

You need these from the Chatwoot account you want to connect:

| Variable | Where to find it | Required |
|----------|-----------------|----------|
| `CHATWOOT_BASE_URL` | Your Chatwoot instance URL (e.g. `https://app.chatwoot.com` or your self-hosted URL) | **Yes** |
| `CHATWOOT_USER_TOKEN` | Chatwoot → Profile → Access Token (click avatar → "..." → copy token) | **Yes** |
| `CHATWOOT_DEFAULT_ACCOUNT_ID` | The account number visible in the URL when logged in (e.g. `/app/accounts/2/...` → `2`) | **Yes** |
| `CHATWOOT_DB_HOST` | Postgres host (for direct DB queries) | Optional |
| `CHATWOOT_DB_PORT` | Postgres port | Optional |
| `CHATWOOT_DB_USER` | Postgres user | Optional |
| `CHATWOOT_DB_PASSWORD` | Postgres password | Optional |
| `CHATWOOT_DB_NAME` | Postgres database name | Optional |

> The DB variables are only needed for the `query_chatwoot_db` tool (advanced SQL queries). All other 29 tools work with just the first 3 variables.

### 3. Add to Claude Code `.mcp.json`

Add this block to your `.mcp.json` file (in your project root or `~/.claude/.mcp.json` for global):

```json
{
  "mcpServers": {
    "chatwoot": {
      "command": "/path/to/chatwoot-mcp-server/.venv/bin/python",
      "args": ["/path/to/chatwoot-mcp-server/run_server.py"],
      "env": {
        "CHATWOOT_BASE_URL": "https://your-chatwoot-instance.com",
        "CHATWOOT_USER_TOKEN": "your-access-token-here",
        "CHATWOOT_DEFAULT_ACCOUNT_ID": "2"
      }
    }
  }
}
```

**With DB access** (for `query_chatwoot_db`):

```json
{
  "mcpServers": {
    "chatwoot": {
      "command": "/path/to/chatwoot-mcp-server/.venv/bin/python",
      "args": ["/path/to/chatwoot-mcp-server/run_server.py"],
      "env": {
        "CHATWOOT_BASE_URL": "https://your-chatwoot-instance.com",
        "CHATWOOT_USER_TOKEN": "your-access-token-here",
        "CHATWOOT_DEFAULT_ACCOUNT_ID": "2",
        "CHATWOOT_DB_HOST": "your-db-host",
        "CHATWOOT_DB_PORT": "5432",
        "CHATWOOT_DB_USER": "postgres",
        "CHATWOOT_DB_PASSWORD": "your-db-password",
        "CHATWOOT_DB_NAME": "chatwoot"
      }
    }
  }
}
```

### 4. Restart Claude Code

MCP servers load on startup. After editing `.mcp.json`, restart your Claude Code session.

### 5. Verify

Ask Claude: "list my Chatwoot conversations" — it should call `list_conversations` and show results.

---

## Multiple Accounts

To connect multiple Chatwoot accounts, add separate entries in `.mcp.json` with different names:

```json
{
  "mcpServers": {
    "chatwoot-account-a": {
      "command": "/path/to/chatwoot-mcp-server/.venv/bin/python",
      "args": ["/path/to/chatwoot-mcp-server/run_server.py"],
      "env": {
        "CHATWOOT_BASE_URL": "https://chatwoot-a.example.com",
        "CHATWOOT_USER_TOKEN": "token-for-account-a",
        "CHATWOOT_DEFAULT_ACCOUNT_ID": "1"
      }
    },
    "chatwoot-account-b": {
      "command": "/path/to/chatwoot-mcp-server/.venv/bin/python",
      "args": ["/path/to/chatwoot-mcp-server/run_server.py"],
      "env": {
        "CHATWOOT_BASE_URL": "https://chatwoot-b.example.com",
        "CHATWOOT_USER_TOKEN": "token-for-account-b",
        "CHATWOOT_DEFAULT_ACCOUNT_ID": "3"
      }
    }
  }
}
```

Each entry runs its own server instance with its own credentials. The tools will appear with different prefixes (e.g. `mcp__chatwoot-account-a__list_conversations`).

---

## Available Tools (30)

### Profile & Accounts
| Tool | Description |
|------|-------------|
| `get_profile` | Get authenticated user's profile |
| `list_accounts` | List all accounts the user can access |
| `get_account` | Get account details |

### Conversations
| Tool | Description |
|------|-------------|
| `list_conversations` | List conversations by status (open/resolved/pending/snoozed) |
| `get_conversation` | Get a specific conversation |
| `search_conversations` | Search conversations by query |
| `get_conversation_messages` | Get all messages in a conversation |
| `send_message` | Send a message (outgoing or private internal note) |
| `update_conversation` | Change status, assign agent, or add label |
| `assign_conversation` | Assign conversation to an agent |
| `filter_conversations` | Advanced filtering with multiple conditions |
| `conversation_counts_by_status` | Count conversations by status |

### Contacts
| Tool | Description |
|------|-------------|
| `list_contacts` | List all contacts |
| `search_contacts` | Search contacts by name, email, or phone |
| `get_contact` | Get contact details |
| `get_contact_conversations` | Get all conversations for a contact |
| `create_contact` | Create a new contact |
| `update_contact` | Update contact details or custom attributes |

### Inboxes
| Tool | Description |
|------|-------------|
| `list_inboxes` | List all inboxes (WhatsApp, email, web, etc.) |
| `get_inbox` | Get inbox details and message templates |

### Team & Agents
| Tool | Description |
|------|-------------|
| `list_agents` | List all agents |
| `list_teams` | List all teams |

### Labels & Config
| Tool | Description |
|------|-------------|
| `list_labels` | List all labels |
| `create_label` | Create a new label |
| `list_canned_responses` | List quick reply templates |
| `list_custom_attributes` | List custom attribute definitions |

### Reports & Counts
| Tool | Description |
|------|-------------|
| `get_account_report` | Account-level report summary |
| `get_conversation_counts` | Conversation counts (mine/assigned/unassigned/all) |

### Notifications
| Tool | Description |
|------|-------------|
| `list_notifications` | List notifications |

### Direct Database
| Tool | Description |
|------|-------------|
| `query_chatwoot_db` | Run read-only SQL against the Chatwoot Postgres DB |

---

## How to Get Your Chatwoot Access Token

1. Log into your Chatwoot instance
2. Click your avatar (bottom-left)
3. Go to **Profile Settings**
4. Scroll to **Access Token** section
5. Copy the token

If you're an admin, you can also create tokens for other users via the API.

---

## Requirements

- Python 3.10+
- `mcp` (MCP SDK)
- `psycopg2-binary` (only if using `query_chatwoot_db`)

---

## License

Internal tool by [Automaziot.ai](https://automaziot.ai)
