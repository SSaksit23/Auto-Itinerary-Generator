"""
app/routers/openclaw.py — OpenClaw Gateway callback endpoint

OpenClaw posts back to /openclaw/callback after routing a message
to the appropriate agent runtime and receiving its response.
"""
import structlog
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import Optional
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

router = APIRouter()


class OpenClawCallbackPayload(BaseModel):
    session_id: str
    sender_id: str          # LINE user ID
    agent: str              # which agent handled it
    response: str           # agent's text response
    action: Optional[str] = None     # optional: "send_flex", "pipeline_start", etc.
    action_data: Optional[dict] = None  # payload for structured actions


@router.post("/callback")
async def openclaw_callback(
    payload: OpenClawCallbackPayload,
    x_openclaw_secret: Optional[str] = Header(None),
):
    """
    Receives routed responses from OpenClaw Gateway.
    Validates secret header and dispatches the response or action.
    """
    # Validate shared secret (set OPENCLAW_CALLBACK_SECRET=same value as OpenClaw config)
    if x_openclaw_secret != settings.openclaw_callback_secret:
        raise HTTPException(status_code=403, detail="Invalid OpenClaw callback secret")

    logger.info(
        "OpenClaw callback received",
        session_id=payload.session_id,
        agent=payload.agent,
        action=payload.action,
    )

    # If no special action, the agent's text response was already delivered
    # to the user by OpenClaw before calling this callback.
    if not payload.action:
        return {"status": "ok"}

    # Handle structured actions the agent runtime requested
    if payload.action == "pipeline_start":
        # OpenClaw confirmed the user pressed "confirm" — trigger the full pipeline
        from app.database import AsyncSessionLocal
        from app.agents.orchestrator import OrchestratorAgent
        async with AsyncSessionLocal() as db:
            orchestrator = OrchestratorAgent(db)
            trip_id = (payload.action_data or {}).get("trip_id")
            extracted = (payload.action_data or {}).get("extracted", {})
            overrides = (payload.action_data or {}).get("overrides", {})
            if trip_id:
                await orchestrator.run_pipeline(
                    payload.sender_id, trip_id, extracted, overrides
                )

    elif payload.action == "send_text":
        # OpenClaw asks us to push a text message via LINE
        from app.services.line_service import LineService
        line_svc = LineService()
        text = (payload.action_data or {}).get("text", payload.response)
        await line_svc.push_text(payload.sender_id, text)

    return {"status": "ok", "action": payload.action}


@router.get("/health")
async def openclaw_health():
    """Check connectivity to OpenClaw gateway."""
    from app.services.openclaw_service import get_openclaw
    oc = get_openclaw()
    try:
        import httpx
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(f"{settings.openclaw_api_url}/health")
            return {"openclaw_gateway": "ok" if resp.status_code == 200 else "error"}
    except Exception as e:
        return {"openclaw_gateway": "unreachable", "detail": str(e)}
