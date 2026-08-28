"""
Chatwoot MCP Server

Model Context Protocol server for Chatwoot — conversations, contacts, messages,
inboxes, accounts, agents, labels, teams, and more.

Covers the full Chatwoot API v1 for CEO-level visibility and operations.
"""

import os
import json
from typing import Any, Optional
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
import re

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("chatwoot", json_response=True)

# ============================================================================
# Configuration
# ============================================================================

def get_config(account_id: Optional[str] = None) -> dict[str, str]:
    """Resolve Chatwoot credentials.

    T.I CONNECT runs two Chatwoot instances during migration:
    - old: chat.branorai.com, account 21
    - new/Astra: chat.ticonnecte.com.br, account 1

    Critical fix 2026-07-16: conversation IDs overlap across instances. If the
    tool receives account_id=1, it must use ASTRA_* credentials/base URL instead
    of trying /accounts/1 on the old Chatwoot (which produced 401 and caused Mimi
    to fall back/mix customer records).
    """
    aid = str(account_id or os.environ.get("CHATWOOT_DEFAULT_ACCOUNT_ID", "2"))
    astra_account = os.environ.get("ASTRA_CHATWOOT_ACCOUNT_ID", "1")
    if aid == str(astra_account) and os.environ.get("ASTRA_CHATWOOT_BASE_URL"):
        return {
            "base_url": os.environ.get("ASTRA_CHATWOOT_BASE_URL", "").rstrip("/"),
            "user_token": os.environ.get("ASTRA_CHATWOOT_USER_TOKEN", ""),
            # Usado só pra mensagens REAIS pro cliente (send_attachment/enviar_boleto_anexo)
            "agentbot_token": os.environ.get("ASTRA_CHATWOOT_AGENTBOT_TOKEN", ""),
            "default_account_id": astra_account,
        }
    return {
        "base_url": os.environ.get("CHATWOOT_BASE_URL", "").rstrip("/"),
        "user_token": os.environ.get("CHATWOOT_USER_TOKEN", ""),
        # Usado só pra mensagens REAIS pro cliente (send_attachment/enviar_boleto_anexo)
        # -- nunca o user_token pra isso: mensagem enviada com token de usuário aparece
        # no Chatwoot como se um humano (Thiago) tivesse digitado, e o OpenClaw pausa a
        # Mimi por `pauseMinutes` toda vez que detecta uma mensagem de agente humano
        # (lógica de handoff) -- bug real encontrado ao vivo 2026-07-13: cada boleto
        # enviado por `enviar_boleto_anexo` estava se autossilenciando por 5 minutos,
        # a Mimi ficava muda bem na hora que o cliente respondia "me manda o pix".
        "agentbot_token": os.environ.get("CHATWOOT_AGENTBOT_TOKEN", ""),
        "default_account_id": os.environ.get("CHATWOOT_DEFAULT_ACCOUNT_ID", "2"),
    }


def account_id_from_path(path: str) -> Optional[str]:
    match = re.search(r"/api/v[12]/accounts/([^/]+)", path)
    return match.group(1) if match else None


def api_request(
    method: str,
    path: str,
    data: Optional[dict] = None,
    params: Optional[dict] = None,
) -> Any:
    """Make an authenticated request to Chatwoot API."""
    config = get_config(account_id_from_path(path))
    if not config["base_url"] or not config["user_token"]:
        return {"error": "Missing CHATWOOT_BASE_URL or CHATWOOT_USER_TOKEN"}

    url = f"{config['base_url']}{path}"
    if params:
        filtered = {k: v for k, v in params.items() if v is not None}
        if filtered:
            url += "?" + urlencode(filtered)

    headers = {
        "api_access_token": config["user_token"],
        "Content-Type": "application/json",
    }

    body = json.dumps(data).encode() if data else None
    req = Request(url, data=body, headers=headers, method=method)

    try:
        with urlopen(req, timeout=30) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw else {"status": "ok"}
    except HTTPError as e:
        error_body = e.read().decode() if e.fp else ""
        return {"error": f"HTTP {e.code}", "detail": error_body}
    except Exception as e:
        return {"error": str(e)}


def acct(account_id: Optional[str] = None) -> str:
    """Resolve account ID — use provided or default."""
    return account_id or get_config()["default_account_id"]


# ============================================================================
# Profile & Accounts
# ============================================================================

@mcp.tool()
def get_profile() -> dict:
    """Get the authenticated user's profile, including all accounts."""
    return api_request("GET", "/api/v1/profile")


@mcp.tool()
def list_accounts() -> dict:
    """List all accounts the user has access to."""
    profile = api_request("GET", "/api/v1/profile")
    if "error" in profile:
        return profile
    return {"accounts": profile.get("accounts", [])}


@mcp.tool()
def get_account(account_id: Optional[str] = None) -> dict:
    """Get account details."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}")


# ============================================================================
# Conversations
# ============================================================================

@mcp.tool()
def list_conversations(
    account_id: Optional[str] = None,
    status: str = "open",
    assignee_type: str = "all",
    page: int = 1,
) -> dict:
    """List conversations. status: open/resolved/pending/snoozed. assignee_type: me/unassigned/all."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/conversations", params={
        "status": status,
        "assignee_type": assignee_type,
        "page": str(page),
    })


@mcp.tool()
def get_conversation(conversation_id: int, account_id: Optional[str] = None) -> dict:
    """Get a specific conversation by display ID."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/conversations/{conversation_id}")


@mcp.tool()
def search_conversations(q: str, account_id: Optional[str] = None, page: int = 1) -> dict:
    """Search conversations by query string."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/conversations/search", params={
        "q": q, "page": str(page),
    })


@mcp.tool()
def get_conversation_messages(
    conversation_id: int,
    account_id: Optional[str] = None,
) -> dict:
    """Get all messages in a conversation."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/conversations/{conversation_id}/messages")


@mcp.tool()
def send_attachment(
    conversation_id: int,
    base64_content: str,
    filename: str = "arquivo.pdf",
    mime_type: str = "application/pdf",
    content: str = "",
    account_id: Optional[str] = None,
) -> dict:
    """Send a file attachment (PDF, image etc) in a conversation, base64-encoded.
    Use this for boletos/faturas — text alone can't deliver a scannable PDF/QR.
    content: optional text caption to send alongside the attachment."""
    import base64
    import uuid

    aid = acct(account_id)
    config = get_config(aid)
    if not config["base_url"] or not config["agentbot_token"]:
        return {"error": "Missing CHATWOOT_BASE_URL or CHATWOOT_AGENTBOT_TOKEN"}

    try:
        file_bytes = base64.b64decode(base64_content)
    except Exception as e:
        return {"error": f"invalid base64_content: {e}"}

    boundary = f"----openclawBoundary{uuid.uuid4().hex}"
    parts = []

    def add_field(name: str, value: str):
        parts.append(f"--{boundary}\r\n".encode())
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
        parts.append(f"{value}\r\n".encode())

    add_field("message_type", "outgoing")
    add_field("private", "false")
    if content:
        add_field("content", content)
    parts.append(f"--{boundary}\r\n".encode())
    parts.append(f'Content-Disposition: form-data; name="attachments[]"; filename="{filename}"\r\n'.encode())
    parts.append(f"Content-Type: {mime_type}\r\n\r\n".encode())
    parts.append(file_bytes)
    parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())

    body = b"".join(parts)
    url = f"{config['base_url']}/api/v1/accounts/{aid}/conversations/{conversation_id}/messages"
    headers = {
        # agentbot_token, não user_token -- ver comentário em get_config().
        "api_access_token": config["agentbot_token"],
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }
    req = Request(url, data=body, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=30) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw else {"status": "ok"}
    except HTTPError as e:
        error_body = e.read().decode() if e.fp else ""
        return {"error": f"HTTP {e.code}", "detail": error_body}
    except Exception as e:
        return {"error": str(e)}


def _send_attachment_bytes(conversation_id, file_bytes, filename, mime_type, content, account_id=None):
    """Mesma lógica de send_attachment, mas recebendo bytes já decodificados —
    usado internamente por enviar_boleto_anexo pra nunca precisar que o modelo
    reproduza um base64 longo como argumento (LLMs corrompem strings longas assim,
    causando 'invalid base64_content: Incorrect padding' — bug real visto em produção
    em 2026-07-11)."""
    import uuid

    aid = acct(account_id)
    config = get_config(aid)
    boundary = f"----openclawBoundary{uuid.uuid4().hex}"
    parts = []

    def add_field(name: str, value: str):
        parts.append(f"--{boundary}\r\n".encode())
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
        parts.append(f"{value}\r\n".encode())

    add_field("message_type", "outgoing")
    add_field("private", "false")
    if content:
        add_field("content", content)
    parts.append(f"--{boundary}\r\n".encode())
    parts.append(f'Content-Disposition: form-data; name="attachments[]"; filename="{filename}"\r\n'.encode())
    parts.append(f"Content-Type: {mime_type}\r\n\r\n".encode())
    parts.append(file_bytes)
    parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())

    body = b"".join(parts)
    url = f"{config['base_url']}/api/v1/accounts/{aid}/conversations/{conversation_id}/messages"
    headers = {
        # agentbot_token, não user_token -- ver comentário em get_config().
        "api_access_token": config["agentbot_token"],
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }
    req = Request(url, data=body, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=30) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw else {"status": "ok"}
    except HTTPError as e:
        error_body = e.read().decode() if e.fp else ""
        return {"error": f"HTTP {e.code}", "detail": error_body}
    except Exception as e:
        return {"error": str(e)}


def _ixc_get_config():
    return {
        "base_url": os.environ.get("IXC_API_URL", "").rstrip("/"),
        "user": os.environ.get("IXC_API_USER", ""),
        "token": os.environ.get("IXC_API_TOKEN", ""),
    }


@mcp.tool()
def enviar_boleto_anexo(
    id_titulo: str,
    conversation_id: int,
    content: str = "",
    account_id: Optional[str] = None,
) -> dict:
    """Busca o boleto (PDF/QR) no IXC e já envia como anexo na conversa, tudo no
    servidor — nunca peça o base64 como argumento separado (send_attachment com
    base64_content montado por você quebra em boletos grandes: o modelo corrompe
    strings base64 longas ao reproduzi-las, gerando 'Incorrect padding'). Use esta
    tool sempre que for mandar boleto/fatura em PDF pro cliente."""
    import base64

    ixc_config = _ixc_get_config()
    if not ixc_config["base_url"] or not ixc_config["user"] or not ixc_config["token"]:
        return {"error": "IXC_API_URL / IXC_API_USER / IXC_API_TOKEN não configurados"}

    auth = base64.b64encode(f"{ixc_config['user']}:{ixc_config['token']}".encode()).decode()
    params = {
        "boletos": id_titulo, "juro": "N", "multa": "N",
        "atualiza_boleto": "N", "tipo_boleto": "arquivo", "base64": "S",
    }
    ixc_req = Request(
        f"{ixc_config['base_url']}/get_boleto",
        data=json.dumps(params).encode(),
        headers={"Authorization": f"Basic {auth}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(ixc_req, timeout=30) as resp:
            raw = resp.read()
    except HTTPError as e:
        return {"error": f"IXC HTTP {e.code}", "detail": e.read().decode(errors='replace')}
    except Exception as e:
        return {"error": f"falha ao consultar boleto no IXC: {e}"}

    try:
        already_b64 = base64.b64decode(raw, validate=True)
        if already_b64[:5] == b"%PDF-":
            file_bytes = already_b64
        else:
            raise ValueError("não é PDF")
    except Exception:
        file_bytes = raw if raw[:5] == b"%PDF-" else base64.b64decode(raw)

    if file_bytes[:5] != b"%PDF-":
        return {"error": "IXC não retornou um PDF válido pra este título"}

    return _send_attachment_bytes(
        conversation_id, file_bytes, f"boleto_{id_titulo}.pdf", "application/pdf", content, account_id,
    )


@mcp.tool()
def send_message(
    conversation_id: int,
    content: str,
    message_type: str = "outgoing",
    private: bool = False,
    account_id: Optional[str] = None,
) -> dict:
    """Send a message in a conversation. message_type: outgoing/incoming. private=True for internal notes.

    🚨 NUNCA chame isso durante atendimento normal/interativo — sua resposta de texto já é
    entregue automaticamente pro cliente, chamar isso duplica a mensagem. Só use em fluxos batch
    sem conversa "atual" (ex: sweep de lembrete de pagamento), onde você precisa mandar mensagem
    pra uma conversa diferente da que originou o turno."""
    return api_request("POST", f"/api/v1/accounts/{acct(account_id)}/conversations/{conversation_id}/messages", data={
        "content": content,
        "message_type": message_type,
        "private": private,
    })


@mcp.tool()
def update_conversation(
    conversation_id: int,
    status: Optional[str] = None,
    assignee_id: Optional[int] = None,
    priority: Optional[str] = None,
    label: Optional[str] = None,
    remove_label: Optional[str] = None,
    custom_attributes: Optional[dict] = None,
    account_id: Optional[str] = None,
) -> dict:
    """Update conversation — change status (open/resolved/pending/snoozed), assign agent, set
    priority (urgent/high/medium/low/nil), add/remove ONE label, and/or merge conversation-level
    custom_attributes. Labels are merged safely (reads current labels first, then writes the full
    set back via Chatwoot's dedicated labels endpoint) — this never wipes out other labels already
    on the conversation, unlike a raw PATCH with a single-element labels array. custom_attributes
    is shallow-merged with whatever is already set (existing keys not passed here are preserved)."""
    aid = acct(account_id)
    data = {}
    if assignee_id is not None:
        data["assignee_id"] = assignee_id
    if priority:
        data["priority"] = priority

    handoff_labels = {"ia-escalar-humano", "atendimento-humano", "mimi-nao-responder"}
    handoff_requested = bool(
        assignee_id is not None
        or (label in handoff_labels if label else False)
        or (custom_attributes or {}).get("ia_pausada") is True
        or (custom_attributes or {}).get("mimi_nao_responder") is True
    )
    # Safety rail for Mimi: conversation handed to a human must be visible in the
    # human queue. Pending is only for bot-owned 360dialog/template follow-ups.
    if handoff_requested and status not in {"resolved", "snoozed"}:
        status = "open"

    result = {}
    if status:
        # Chatwoot/AstraChat returns 200 for PATCH /conversations with status but does not
        # actually change the conversation status. The reliable endpoint is toggle_status.
        result["status"] = api_request(
            "POST", f"/api/v1/accounts/{aid}/conversations/{conversation_id}/toggle_status", data={"status": status}
        )
    if data:
        result["conversation"] = api_request(
            "PATCH", f"/api/v1/accounts/{aid}/conversations/{conversation_id}", data=data
        )
    if custom_attributes:
        conv = api_request("GET", f"/api/v1/accounts/{aid}/conversations/{conversation_id}")
        current = (conv.get("custom_attributes") or {}) if isinstance(conv, dict) else {}
        merged = {**current, **custom_attributes}
        result["custom_attributes"] = api_request(
            "POST", f"/api/v1/accounts/{aid}/conversations/{conversation_id}/custom_attributes",
            data={"custom_attributes": merged},
        )
    if label or remove_label:
        current = api_request("GET", f"/api/v1/accounts/{aid}/conversations/{conversation_id}/labels")
        labels = set(current.get("payload", [])) if isinstance(current, dict) else set()
        if label:
            labels.add(label)
        if remove_label:
            labels.discard(remove_label)
        result["labels"] = api_request(
            "POST", f"/api/v1/accounts/{aid}/conversations/{conversation_id}/labels",
            data={"labels": sorted(labels)},
        )
    return result or {"status": "no-op"}


@mcp.tool()
def assign_conversation(
    conversation_id: int,
    assignee_id: Optional[int] = None,
    team_id: Optional[int] = None,
    account_id: Optional[str] = None,
) -> dict:
    """Assign a conversation to an agent (assignee_id) and/or route it to a team/queue (team_id) —
    e.g. team_id 8 = "retenção" on this account. Use `list_teams` to look up team ids/names if
    unsure. Pass at least one of assignee_id/team_id."""
    data = {}
    if assignee_id is not None:
        data["assignee_id"] = assignee_id
    if team_id is not None:
        data["team_id"] = team_id
    aid = acct(account_id)
    result = api_request("POST", f"/api/v1/accounts/{aid}/conversations/{conversation_id}/assignments", data=data)
    # Assignment is handoff. Keep it open for the human queue, never pending.
    opened = api_request(
        "POST", f"/api/v1/accounts/{aid}/conversations/{conversation_id}/toggle_status", data={"status": "open"}
    )
    return {"assignment": result, "status": opened}


@mcp.tool()
def add_private_note(conversation_id: int, content: str, account_id: Optional[str] = None) -> dict:
    """Add an internal/private note to a conversation — NOT visible to the customer, only to
    human agents. Use this for handoff context (e.g. summarizing a retention conversation before
    transferring to a human) instead of `send_message`, which is reserved for customer-facing
    batch flows outside normal interactive chat."""
    return api_request("POST", f"/api/v1/accounts/{acct(account_id)}/conversations/{conversation_id}/messages", data={
        "content": content,
        "message_type": "outgoing",
        "private": True,
    })


_URGENCIA_PARA_PRIORITY = {"critica": "urgent", "alta": "high", "media": "medium", "baixa": "low"}

# Pipelines reais do plugin CRM (chat.branorai.com/swagger/pipeline-api.json),
# confirmados via GET /pipelines em 2026-07-13 -- não confiar em versões antigas.
# 13 Vendas B2C (71 Lead, 72 Contato, 73 Demonstracao, 74 Proposta, 75 Venda
#    Pagamento, 107 Agendamento, 108 Pesquisa, 109 Finalizado)
# 16 Suporte Técnico (87 Início, 88 Diagnóstico, 89 Suporte externo,
#    90 Pesquisa na Finalização, 110 Pesquisa com 8 dias, 91 Resolvido)
# 17 Financeiro (92 Primeiro Contato, 93 2ª Via, 94 Desbloqueio, 95 Negociação, 96 Finalizado)
# 18 Cancelamento (97 Triagem, 98 Entendendo o Problema, 99 Teste Técnico, 100 Retidos, 101 Perdidos)
# 19 Mudança de Endereço (102 Triagem, 103 Confirmação, 104 Pagamento, 105 Instalação, 106 Finalizado)


@mcp.tool()
def mover_pipeline(
    conversation_id: int, pipeline_id: int, pipeline_stage_id: int,
    title: str = "", urgencia: str = "media", account_id: Optional[str] = None,
) -> dict:
    """AÇÃO REAL: move (ou cria, se ainda não existir) o deal do CRM ligado a esta
    conversa pro pipeline/stage certo. Um deal por conversa por pipeline — reusa
    se já existir, nunca cria duplicado.

    🚨 Isso é o mecanismo real que "aplicar tag jornada-X" nos fluxos do prompt
    depende — sem chamar esta tool de verdade, o deal nunca é criado/movido,
    mesmo que a conversa esteja com a label certa. Chame sempre que um fluxo
    disser "mover pipeline pro stage Y".

    urgencia: critica|alta|media|baixa — vira priority urgent/high/medium/low no deal.
    """
    if not conversation_id or not pipeline_id or not pipeline_stage_id:
        return {"error": "conversation_id, pipeline_id e pipeline_stage_id são obrigatórios"}
    acc = acct(account_id)
    priority = _URGENCIA_PARA_PRIORITY.get(urgencia, "medium")

    existing = api_request(
        "GET", f"/api/v1/accounts/{acc}/deals",
        params={"conversation_id": conversation_id, "pipeline_id": pipeline_id},
    )
    if isinstance(existing, dict) and "error" in existing:
        return existing
    deals = existing.get("data", []) if isinstance(existing, dict) else []
    if deals:
        deal_id = deals[0]["id"]
        moved = api_request("PATCH", f"/api/v1/accounts/{acc}/deals/{deal_id}/move", data={
            "pipeline_stage_id": pipeline_stage_id,
        })
        return {"deal_id": deal_id, "criado_agora": False, "resultado": moved}

    conv = api_request("GET", f"/api/v1/accounts/{acc}/conversations/{conversation_id}")
    if isinstance(conv, dict) and "error" in conv:
        return conv
    contact_id = (conv.get("meta") or {}).get("sender", {}).get("id") if isinstance(conv, dict) else None

    created = api_request("POST", f"/api/v1/accounts/{acc}/deals", data={
        "deal": {
            "title": title or f"Conversa {conversation_id}",
            "pipeline_id": pipeline_id,
            "pipeline_stage_id": pipeline_stage_id,
            "conversation_id": int(conversation_id),
            "contact_id": contact_id,
            "priority": priority,
        }
    })
    return {"criado_agora": True, "resultado": created}


# ============================================================================
# Contacts
# ============================================================================

@mcp.tool()
def list_contacts(account_id: Optional[str] = None, page: int = 1) -> dict:
    """List contacts with pagination."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/contacts", params={"page": str(page)})


@mcp.tool()
def search_contacts(q: str, account_id: Optional[str] = None, page: int = 1) -> dict:
    """Search contacts by name, email, or phone."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/contacts/search", params={
        "q": q, "page": str(page),
    })


@mcp.tool()
def get_contact(contact_id: int, account_id: Optional[str] = None) -> dict:
    """Get contact details."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/contacts/{contact_id}")


@mcp.tool()
def get_contact_conversations(contact_id: int, account_id: Optional[str] = None) -> dict:
    """Get all conversations for a contact."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/contacts/{contact_id}/conversations")


@mcp.tool()
def create_contact(
    name: str,
    phone_number: Optional[str] = None,
    email: Optional[str] = None,
    account_id: Optional[str] = None,
) -> dict:
    """Create a new contact."""
    data = {"name": name}
    if phone_number:
        data["phone_number"] = phone_number
    if email:
        data["email"] = email
    return api_request("POST", f"/api/v1/accounts/{acct(account_id)}/contacts", data=data)


@mcp.tool()
def update_contact(
    contact_id: int,
    name: Optional[str] = None,
    phone_number: Optional[str] = None,
    email: Optional[str] = None,
    custom_attributes: Optional[dict] = None,
    account_id: Optional[str] = None,
) -> dict:
    """Update an existing contact."""
    data = {}
    if name:
        data["name"] = name
    if phone_number:
        data["phone_number"] = phone_number
    if email:
        data["email"] = email
    if custom_attributes:
        data["custom_attributes"] = custom_attributes
    return api_request("PUT", f"/api/v1/accounts/{acct(account_id)}/contacts/{contact_id}", data=data)


# ============================================================================
# Inboxes
# ============================================================================

@mcp.tool()
def list_inboxes(account_id: Optional[str] = None) -> dict:
    """List all inboxes for an account."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/inboxes")


@mcp.tool()
def get_inbox(inbox_id: int, account_id: Optional[str] = None) -> dict:
    """Get inbox details."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/inboxes/{inbox_id}")


# ============================================================================
# Agents
# ============================================================================

@mcp.tool()
def list_agents(account_id: Optional[str] = None) -> dict:
    """List all agents in an account."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/agents")


# ============================================================================
# Labels
# ============================================================================

@mcp.tool()
def list_labels(account_id: Optional[str] = None) -> dict:
    """List all labels for an account."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/labels")


@mcp.tool()
def create_label(title: str, description: str = "", color: str = "#1f93ff", account_id: Optional[str] = None) -> dict:
    """Create a new label."""
    return api_request("POST", f"/api/v1/accounts/{acct(account_id)}/labels", data={
        "title": title, "description": description, "color": color,
    })


# ============================================================================
# Teams
# ============================================================================

@mcp.tool()
def list_teams(account_id: Optional[str] = None) -> dict:
    """List all teams for an account."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/teams")


# ============================================================================
# Canned Responses
# ============================================================================

@mcp.tool()
def list_canned_responses(account_id: Optional[str] = None) -> dict:
    """List all canned (quick reply) responses."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/canned_responses")


# ============================================================================
# Reports
# ============================================================================

@mcp.tool()
def get_account_report(
    metric: str = "account",
    type: str = "account",
    since: Optional[str] = None,
    until: Optional[str] = None,
    account_id: Optional[str] = None,
) -> dict:
    """Get account-level reports. metric: account/agent/inbox/label/team. type: account.

    Falls back to conversations/meta if the reports API is unavailable.
    """
    params = {"metric": metric, "type": type}
    if since:
        params["since"] = since
    if until:
        params["until"] = until
    result = api_request("GET", f"/api/v2/accounts/{acct(account_id)}/reports/summary", params=params)
    if "error" in result:
        # Fallback: return conversation meta counts
        return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/conversations/meta")
    return result


@mcp.tool()
def get_conversation_counts(account_id: Optional[str] = None) -> dict:
    """Get conversation counts — mine, assigned, unassigned, all."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/conversations/meta")


# ============================================================================
# Custom Attributes
# ============================================================================

@mcp.tool()
def list_custom_attributes(account_id: Optional[str] = None) -> dict:
    """List all custom attribute definitions."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/custom_attribute_definitions")


# ============================================================================
# Notifications
# ============================================================================

@mcp.tool()
def list_notifications(account_id: Optional[str] = None, page: int = 1) -> dict:
    """List notifications."""
    return api_request("GET", f"/api/v1/accounts/{acct(account_id)}/notifications", params={"page": str(page)})


# ============================================================================
# Conversation Filters
# ============================================================================

@mcp.tool()
def filter_conversations(
    payload: list[dict],
    account_id: Optional[str] = None,
    page: int = 1,
) -> dict:
    """Filter conversations with advanced query.

    payload example: [{"attribute_key": "status", "filter_operator": "equal_to", "values": ["open"], "query_operator": "AND"},
                      {"attribute_key": "assignee_id", "filter_operator": "equal_to", "values": [2]}]

    Supported attribute_keys: status, assignee_id, inbox_id, team_id, label, created_at, etc.
    filter_operators: equal_to, not_equal_to, contains, does_not_contain, is_present, is_not_present.
    """
    return api_request("POST", f"/api/v1/accounts/{acct(account_id)}/conversations/filter", data={
        "payload": payload, "page": page,
    })


# ============================================================================
# Bulk Actions
# ============================================================================

@mcp.tool()
def conversation_counts_by_status(account_id: Optional[str] = None) -> dict:
    """Get a summary of conversation counts grouped by status for all accounts or a specific one."""
    aid = acct(account_id)
    result = {}
    for status in ["open", "resolved", "pending", "snoozed"]:
        resp = api_request("GET", f"/api/v1/accounts/{aid}/conversations", params={
            "status": status, "page": "1",
        })
        count = resp.get("data", {}).get("meta", {}).get("all_count", 0) if isinstance(resp, dict) else 0
        result[status] = count
    return result


# ============================================================================
# Direct DB Query (for advanced queries not covered by API)
# ============================================================================

@mcp.tool()
def query_chatwoot_db(sql: str) -> dict:
    """Run a read-only SQL query against the Chatwoot Postgres database.

    Use for advanced queries the API doesn't support. Examples:
    - SELECT count(*) FROM conversations WHERE account_id=2
    - SELECT c.display_id, ct.name, ct.phone_number FROM conversations c JOIN contacts ct ON c.contact_id=ct.id WHERE c.account_id=2 AND c.status=0 ORDER BY c.last_activity_at DESC LIMIT 20

    Status codes: 0=open, 1=resolved, 2=pending, 3=snoozed
    """
    if not sql.strip().upper().startswith("SELECT"):
        return {"error": "Only SELECT queries are allowed"}

    try:
        import psycopg2
        conn = psycopg2.connect(
            host=os.environ.get("CHATWOOT_DB_HOST", "junction.proxy.rlwy.net"),
            port=int(os.environ.get("CHATWOOT_DB_PORT", "24859")),
            user=os.environ.get("CHATWOOT_DB_USER", "postgres"),
            password=os.environ.get("CHATWOOT_DB_PASSWORD", ""),
            dbname=os.environ.get("CHATWOOT_DB_NAME", "railway"),
            connect_timeout=10,
        )
        conn.set_session(readonly=True)
        cur = conn.cursor()
        cur.execute(sql)
        columns = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
        conn.close()
        return {"columns": columns, "rows": rows, "count": len(rows)}
    except Exception as e:
        return {"error": str(e)}
