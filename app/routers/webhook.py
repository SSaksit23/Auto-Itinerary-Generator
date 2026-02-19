"""
app/routers/webhook.py — LINE Messaging API webhook handler

LINE sends all events (messages, postbacks, follow) to POST /webhook/line
The signature is validated, then events are dispatched to the orchestrator.
"""
import hashlib
import hmac
import base64
import json
import structlog
from fastapi import APIRouter, Request, HTTPException, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.services.line_service import LineService
from app.services.session_service import SessionService
from app.agents.orchestrator import OrchestratorAgent

router = APIRouter()
logger = structlog.get_logger(__name__)
settings = get_settings()


def verify_line_signature(body: bytes, signature: str) -> bool:
    """Validate X-Line-Signature header."""
    hash_val = hmac.new(
        settings.line_channel_secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).digest()
    expected = base64.b64encode(hash_val).decode("utf-8")
    return hmac.compare_digest(expected, signature)


@router.post("/line")
async def line_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Receive and validate LINE webhook events."""
    body = await request.body()
    signature = request.headers.get("X-Line-Signature", "")

    if not verify_line_signature(body, signature):
        logger.warning("Invalid LINE signature")
        raise HTTPException(status_code=400, detail="Invalid signature")

    payload = json.loads(body)
    events = payload.get("events", [])

    for event in events:
        background_tasks.add_task(handle_event, event, db)

    return {"status": "ok"}


async def handle_event(event: dict, db: AsyncSession):
    """Route a LINE event to the appropriate handler."""
    event_type = event.get("type")
    line_service = LineService()
    session_service = SessionService(db)
    orchestrator = OrchestratorAgent(db)

    try:
        if event_type == "message":
            await handle_message(event, line_service, session_service, orchestrator)
        elif event_type == "postback":
            await handle_postback(event, line_service, session_service, orchestrator)
        elif event_type == "follow":
            await handle_follow(event, line_service, db)
    except Exception as e:
        logger.error("Error handling LINE event", event_type=event_type, error=str(e))


async def handle_message(event, line_service, session_service, orchestrator):
    """Handle incoming text/file messages."""
    source = event.get("source", {})
    line_user_id = source.get("userId")
    reply_token = event.get("replyToken")
    message = event.get("message", {})
    msg_type = message.get("type")

    logger.info("LINE message received", user=line_user_id, type=msg_type)

    if msg_type == "text":
        text_content = message.get("text", "")
        await orchestrator.handle_text(
            line_user_id=line_user_id,
            text=text_content,
            reply_token=reply_token,
        )
    elif msg_type in ("image", "file"):
        # User uploaded a quotation document
        file_id = message.get("id")
        await orchestrator.handle_document(
            line_user_id=line_user_id,
            file_id=file_id,
            file_type=msg_type,
            reply_token=reply_token,
        )


async def handle_postback(event, line_service, session_service, orchestrator):
    """Handle Flex Message postback actions (manual override panel)."""
    line_user_id = event.get("source", {}).get("userId")
    reply_token = event.get("replyToken")
    data = event.get("postback", {}).get("data", "")

    logger.info("LINE postback received", user=line_user_id, data=data)
    await orchestrator.handle_postback(
        line_user_id=line_user_id,
        postback_data=data,
        reply_token=reply_token,
    )


async def handle_follow(event, line_service, db):
    """Handle new follower — create user record and send welcome message."""
    line_user_id = event.get("source", {}).get("userId")
    reply_token = event.get("replyToken")

    logger.info("New LINE follower", user=line_user_id)
    await line_service.send_text(
        reply_token=reply_token,
        text=(
            "สวัสดีครับ! 🌏 ยินดีต้อนรับสู่ระบบสร้างโปรแกรมทัวร์อัจฉริยะ\n\n"
            "📄 ส่งไฟล์ใบเสนอราคาทัวร์ (PDF หรือรูปภาพ) มาได้เลยครับ "
            "ระบบจะสร้างโปรแกรมทัวร์ภาษาไทยให้โดยอัตโนมัติ"
        ),
    )
