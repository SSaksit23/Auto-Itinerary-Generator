"""
app/services/openclaw_service.py — OpenClaw Gateway client

OpenClaw is a self-hosted Node.js agent OS (hub-and-spoke architecture).
This client POSTs agent context to the OpenClaw REST API so it can:
  - Manage persistent sessions across channels
  - Route agent-to-agent communications via Session Tools
  - Maintain compacted session history

Flow:
  LINE webhook → FastAPI (signature check) → OpenClaw API → Agent Runtime
  OpenClaw callback → /openclaw/callback → Orchestrator
"""
import httpx
import structlog
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)


class OpenClawService:
    """Client for the OpenClaw Gateway REST API."""

    def __init__(self):
        self.base_url = settings.openclaw_api_url.rstrip("/")
        self.timeout = 30

    # ── Session Management ──────────────────────────────────────────────────

    async def create_or_get_session(self, user_id: str, agent_name: str = "orchestrator") -> dict:
        """
        Register or retrieve an OpenClaw session for a LINE user.
        Returns session metadata including session_id.
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/api/sessions",
                    json={
                        "channel": "line",
                        "sender_id": user_id,
                        "agent": agent_name,
                        "workspace": "itin-creator",
                    },
                )
                resp.raise_for_status()
                return resp.json()
        except httpx.ConnectError:
            logger.warning("OpenClaw gateway not reachable, falling back to direct mode")
            return {"session_id": f"direct-{user_id}", "status": "fallback"}
        except Exception as e:
            logger.error("OpenClaw session error", error=str(e))
            return {"session_id": f"direct-{user_id}", "status": "fallback"}

    # ── Message Relay ───────────────────────────────────────────────────────

    async def relay_message(
        self,
        session_id: str,
        message: str,
        message_type: str = "text",
        attachments: list | None = None,
    ) -> dict:
        """
        Relay an inbound user message to OpenClaw for context assembly
        and agent routing. Returns OpenClaw's routing decision.
        """
        payload = {
            "session_id": session_id,
            "message": message,
            "type": message_type,
            "attachments": attachments or [],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/api/messages",
                    json=payload,
                )
                resp.raise_for_status()
                return resp.json()
        except httpx.ConnectError:
            logger.warning("OpenClaw not reachable, direct processing")
            return {"routed_to": "orchestrator", "status": "fallback"}
        except Exception as e:
            logger.error("OpenClaw relay error", error=str(e))
            return {"routed_to": "orchestrator", "status": "fallback"}

    # ── Agent-to-Agent Communication ────────────────────────────────────────

    async def send_agent_message(
        self,
        from_agent: str,
        to_agent: str,
        session_id: str,
        prompt: str,
        context: dict | None = None,
    ) -> str:
        """
        Use OpenClaw Session Tools to send a prompt from one agent to another.
        Returns the target agent's response text.
        """
        payload = {
            "from": from_agent,
            "to": to_agent,
            "session_id": session_id,
            "prompt": prompt,
            "context": context or {},
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    f"{self.base_url}/api/sessions/{session_id}/agent-message",
                    json=payload,
                )
                resp.raise_for_status()
                return resp.json().get("response", "")
        except httpx.ConnectError:
            logger.warning("OpenClaw not reachable for agent-to-agent call")
            return ""
        except Exception as e:
            logger.error("OpenClaw agent message error", error=str(e))
            return ""

    # ── Memory ──────────────────────────────────────────────────────────────

    async def store_memory(self, session_id: str, memory_type: str, content: dict) -> bool:
        """Store a memory entry in OpenClaw's memory backend."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/api/sessions/{session_id}/memory",
                    json={"type": memory_type, "content": content},
                )
                return resp.status_code == 200
        except Exception:
            return False

    async def search_memory(self, session_id: str, query: str, limit: int = 5) -> list:
        """Search OpenClaw's vector memory for relevant context."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(
                    f"{self.base_url}/api/sessions/{session_id}/memory/search",
                    params={"q": query, "limit": limit},
                )
                resp.raise_for_status()
                return resp.json().get("results", [])
        except Exception:
            return []


# Singleton accessor
_openclaw: OpenClawService | None = None


def get_openclaw() -> OpenClawService:
    global _openclaw
    if _openclaw is None:
        _openclaw = OpenClawService()
    return _openclaw
