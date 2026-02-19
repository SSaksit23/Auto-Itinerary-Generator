"""
app/agents/orchestrator.py — Master orchestrator agent

Receives user messages from LINE and coordinates all specialized agents.
"""
import json
import os
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.agents.base import BaseAgent
from app.models import User, Trip, Session
from app.services.line_service import LineService
from app.services.session_service import SessionService
from app.services.openclaw_service import get_openclaw
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

SYSTEM_PROMPT = """
คุณเป็น Orchestrator Agent ของระบบสร้างโปรแกรมทัวร์อัจฉริยะ
หน้าที่ของคุณ:
1. รับคำขอจากผู้ใช้ผ่าน LINE
2. วิเคราะห์เอกสารใบเสนอราคาทัวร์
3. มอบหมายงานให้ agent ที่เชี่ยวชาญแต่ละด้าน
4. ประสานงานระหว่าง agents
5. ส่งโปรแกรมทัวร์สำเร็จรูปกลับให้ผู้ใช้

ตอบเป็นภาษาไทยเสมอ เว้นแต่ผู้ใช้พูดเป็นภาษาอื่น
"""


class OrchestratorAgent(BaseAgent):
    """Master agent — routes incoming LINE events to the right sub-agents."""

    agent_name = "orchestrator"

    def __init__(self, db: AsyncSession):
        super().__init__(db, model=settings.gemini_model_pro)
        self.line_service = LineService()
        self.session_service = SessionService(db)
        self.openclaw = get_openclaw()

    # ── Entry points ──────────────────────────────────────────────────────

    async def handle_text(self, line_user_id: str, text: str, reply_token: str):
        """Handle a text message from the user."""
        user = await self.session_service.get_or_create_user(line_user_id)
        session = await self.session_service.get_active_session(user.user_id)

        if not session:
            session = await self.session_service.create_session(user.user_id)

        state = session.state
        ctx = session.context or {}

        if state == "awaiting_override":
            # User typed instead of tapping a button — remind them to use buttons
            await self.line_service.send_text(
                reply_token,
                "กรุณากดปุ่มในการ์ดด้านบนเพื่อแก้ไขข้อมูล หรือกด ✅ ยืนยัน เพื่อดำเนินการต่อครับ",
            )

        elif state == "editing_duration":
            # Parse "8 วัน 7 คืน" or just digits like "8" or "8/7"
            overrides = ctx.get("overrides", {})
            days, nights = self._parse_duration(text)
            if days:
                overrides["duration_days"] = days
                overrides["duration_nights"] = nights if nights is not None else max(0, days - 1)
                ctx["overrides"] = overrides
                await self.line_service.send_text(reply_token,
                    f"✅ บันทึกแล้ว: {days} วัน {overrides['duration_nights']} คืน\n"
                    "กรุณากดปุ่มในการ์ดเพื่อยืนยันหรือแก้ไขข้อมูลอื่นต่อ")
            else:
                await self.line_service.send_text(reply_token,
                    "ไม่เข้าใจรูปแบบ กรุณาพิมพ์ เช่น: 8 วัน 7 คืน หรือ 8/7")
            await self.session_service.update_session_state(
                session.session_id, "awaiting_override", ctx)
            # Re-push the updated Flex card
            merged = {**(ctx.get("extracted", {})), **overrides}
            flex = self.line_service.build_override_flex(merged)
            await self._push_message(line_user_id, flex, merged)

        elif state == "editing_hotels":
            # Each line is a hotel name
            overrides = ctx.get("overrides", {})
            hotel_names = [h.strip() for h in text.splitlines() if h.strip()]
            if hotel_names:
                overrides["hotels"] = [{"hotel_name": n} for n in hotel_names]
                ctx["overrides"] = overrides
                await self.line_service.send_text(reply_token,
                    f"✅ บันทึกโรงแรม {len(hotel_names)} แห่งแล้ว\n"
                    "กรุณากดปุ่มในการ์ดเพื่อยืนยันหรือแก้ไขข้อมูลอื่นต่อ")
            else:
                await self.line_service.send_text(reply_token, "กรุณาพิมพ์ชื่อโรงแรมอย่างน้อย 1 ชื่อ")
            await self.session_service.update_session_state(
                session.session_id, "awaiting_override", ctx)
            merged = {**(ctx.get("extracted", {})), **overrides}
            flex = self.line_service.build_override_flex(merged)
            await self._push_message(line_user_id, flex, merged)

        elif state == "editing_optionals":
            # Each line is an optional tour name
            overrides = ctx.get("overrides", {})
            opt_names = [o.strip() for o in text.splitlines() if o.strip()]
            if opt_names:
                overrides["optional_override"] = opt_names
                ctx["overrides"] = overrides
                await self.line_service.send_text(reply_token,
                    f"✅ บันทึก {len(opt_names)} Optional Tour แล้ว\n"
                    "กรุณากดปุ่มในการ์ดเพื่อยืนยันหรือแก้ไขข้อมูลอื่นต่อ")
            else:
                await self.line_service.send_text(reply_token, "กรุณาพิมพ์รายการ Optional Tour อย่างน้อย 1 รายการ")
            await self.session_service.update_session_state(
                session.session_id, "awaiting_override", ctx)
            merged = {**(ctx.get("extracted", {})), **overrides}
            flex = self.line_service.build_override_flex(merged)
            await self._push_message(line_user_id, flex, merged)

        else:
            # Idle / general help / greeting
            await self.line_service.send_text(
                reply_token,
                "📄 กรุณาส่งไฟล์ใบเสนอราคาทัวร์ (PDF หรือรูปภาพ) มาได้เลยครับ\n"
                "ระบบจะดึงข้อมูลและสร้างโปรแกรมทัวร์ให้โดยอัตโนมัติ 🌏",
            )

    async def handle_document(
        self, line_user_id: str, file_id: str, file_type: str, reply_token: str
    ):
        """Handle an uploaded quotation document — start the pipeline."""
        from app.agents.extractor import ExtractionAgent
        from app.models import Trip

        user = await self.session_service.get_or_create_user(line_user_id)
        session = await self.session_service.create_session(user.user_id)

        await self.line_service.send_text(
            reply_token,
            "⏳ กำลังประมวลผลเอกสารใบเสนอราคา กรุณารอสักครู่...",
        )

        # 1. Download file from LINE
        file_bytes = await self.line_service.download_file(file_id)

        # Determine MIME type
        mime_type = "application/pdf" if file_type == "file" else "image/jpeg"

        # 2. Save file
        os.makedirs(settings.upload_dir, exist_ok=True)
        file_path = f"{settings.upload_dir}/{file_id}.{'pdf' if file_type == 'file' else 'jpg'}"
        with open(file_path, "wb") as f:
            f.write(file_bytes)

        # 3. Create trip record (placeholder)
        trip = Trip(
            user_id=user.user_id,
            trip_name="กำลังประมวลผล...",
            status="extracting",
            quotation_document_path=file_path,
        )
        self.db.add(trip)
        await self.db.flush()

        # Update session with trip
        await self.session_service.update_session_state(
            session.session_id, "extracting", context={"trip_id": trip.trip_id}
        )

        # 4. Run extraction agent
        extractor = ExtractionAgent(self.db)
        extracted = await extractor.extract(file_bytes, mime_type, trip.trip_id)

        # 5. Send override panel to user (push message — reply token already used)
        from app.services.line_service import LineService
        line_svc = LineService()
        flex_content = line_svc.build_override_flex(extracted)

        # Use push message since reply token is consumed
        await self._push_message(line_user_id, flex_content, extracted)

        await self.session_service.update_session_state(
            session.session_id,
            "awaiting_override",
            context={
                "trip_id": trip.trip_id,
                "extracted": extracted,
                "overrides": {},
            },
        )

    async def handle_postback(self, line_user_id: str, postback_data: str, reply_token: str):
        """Handle postback actions from Flex Message buttons (manual override)."""
        user = await self.session_service.get_or_create_user(line_user_id)
        session = await self.session_service.get_active_session(user.user_id)

        if not session:
            await self.line_service.send_text(reply_token, "เซสชันหมดอายุ กรุณาส่งเอกสารใหม่อีกครั้งครับ")
            return

        action = self._parse_postback(postback_data)
        ctx = session.context or {}

        if action == "confirm_extraction":
            await self.line_service.send_text(
                reply_token,
                "✅ ยืนยันแล้ว! กำลังสร้างโปรแกรมทัวร์... อาจใช้เวลา 2-3 นาทีครับ 🚀",
            )
            # Fire-and-forget the full pipeline
            import asyncio
            asyncio.create_task(
                self._run_full_pipeline(line_user_id, session, ctx)
            )

        elif action == "edit_duration":
            await self.line_service.send_text(
                reply_token,
                "กรุณาพิมพ์จำนวนวันและคืนที่ต้องการ เช่น: 8 วัน 7 คืน",
            )
            await self.session_service.update_session_state(
                session.session_id, "editing_duration", ctx
            )

        elif action == "edit_hotels":
            await self.line_service.send_text(
                reply_token,
                "กรุณาพิมพ์ชื่อโรงแรมที่ต้องการแก้ไข (แต่ละโรงแรมขึ้นบรรทัดใหม่)",
            )
            await self.session_service.update_session_state(
                session.session_id, "editing_hotels", ctx
            )

        elif action == "edit_optionals":
            await self.line_service.send_text(
                reply_token,
                "กรุณาพิมพ์รายการ Optional Tour ที่ต้องการรวม/ยกเว้น",
            )
            await self.session_service.update_session_state(
                session.session_id, "editing_optionals", ctx
            )

    # ── Internal helpers ──────────────────────────────────────────────────

    def _parse_postback(self, data: str) -> str:
        """Parse 'action=xxx' postback data strings."""
        try:
            parts = dict(kv.split("=") for kv in data.split("&"))
            return parts.get("action", "")
        except Exception:
            return ""

    def _parse_duration(self, text: str):
        """
        Parse duration from Thai or numeric text.
        Handles: '8 วัน 7 คืน', '8/7', '8 7', '8'
        Returns (days, nights) or (None, None).
        """
        import re
        text = text.strip()
        # Thai format: "8 วัน 7 คืน"
        m = re.search(r"(\d+)\s*วัน\s*(\d+)\s*คืน", text)
        if m:
            return int(m.group(1)), int(m.group(2))
        # Slash: "8/7"
        m = re.match(r"^(\d+)/(\d+)$", text)
        if m:
            return int(m.group(1)), int(m.group(2))
        # Two numbers: "8 7"
        m = re.match(r"^(\d+)\s+(\d+)$", text)
        if m:
            return int(m.group(1)), int(m.group(2))
        # Single number: "8"
        m = re.match(r"^(\d+)$", text)
        if m:
            days = int(m.group(1))
            return days, max(0, days - 1)
        return None, None

    async def _push_message(self, line_user_id: str, flex_content: dict, extracted: dict):
        """Push a Flex Message override panel to the user."""
        import httpx
        headers = {
            "Authorization": f"Bearer {settings.line_access_token}",
            "Content-Type": "application/json",
        }
        body = {
            "to": line_user_id,
            "messages": [
                {
                    "type": "flex",
                    "altText": f"ข้อมูลที่ดึงได้: {extracted.get('trip_name', 'ทริปใหม่')}",
                    "contents": flex_content,
                }
            ],
        }
        async with httpx.AsyncClient() as client:
            await client.post(
                "https://api.line.me/v2/bot/message/push",
                headers=headers,
                json=body,
                timeout=30,
            )

    async def _run_full_pipeline(self, line_user_id: str, session, ctx: dict):
        """Run the full agent pipeline after user confirms extraction."""
        from app.agents.planner import TravelPlanningAgent
        from app.agents.content_creator import ContentCreatorAgent
        from app.agents.writer import WriterAgent
        from app.agents.exporter import ExportAgent

        trip_id = ctx.get("trip_id")
        extracted = ctx.get("extracted", {})
        overrides = ctx.get("overrides", {})

        try:
            # Merge overrides into extracted data
            data = {**extracted, **overrides}

            # Step 1: Planning
            planner = TravelPlanningAgent(self.db)
            itinerary = await planner.plan(trip_id, data)

            # Step 2: Content creation
            creator = ContentCreatorAgent(self.db)
            content = await creator.create_content(trip_id, itinerary)

            # Step 3: Document writing
            writer = WriterAgent(self.db)
            docx_path = await writer.write(trip_id, data, itinerary, content)

            # Step 4: Export
            exporter = ExportAgent(self.db)
            pdf_path = await exporter.export(trip_id, docx_path, line_user_id)

            logger.info("Pipeline complete", trip_id=trip_id)

        except Exception as e:
            logger.error("Pipeline failed", trip_id=trip_id, error=str(e))
            await self._push_text_to_user(
                line_user_id,
                f"❌ เกิดข้อผิดพลาด: {str(e)}\nกรุณาลองใหม่อีกครั้งครับ",
            )

    async def _push_text_to_user(self, line_user_id: str, text: str):
        """Push a plain text message to a user."""
        import httpx
        headers = {
            "Authorization": f"Bearer {settings.line_access_token}",
            "Content-Type": "application/json",
        }
        body = {
            "to": line_user_id,
            "messages": [{"type": "text", "text": text}],
        }
        async with httpx.AsyncClient() as client:
            await client.post(
                "https://api.line.me/v2/bot/message/push",
                headers=headers, json=body, timeout=30
            )
