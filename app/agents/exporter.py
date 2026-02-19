"""
app/agents/exporter.py — Export Agent

Triggers n8n to convert DOCX → PDF, then delivers both files to the user via LINE.
Also saves document records to the DB.
"""
import os
import httpx
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.agents.base import BaseAgent
from app.models import Trip, Document
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)


class ExportAgent(BaseAgent):
    """Triggers n8n for DOCX→PDF conversion and delivers files via LINE."""

    agent_name = "exporter"

    def __init__(self, db: AsyncSession):
        super().__init__(db, model=settings.gemini_model_flash)

    async def export(self, trip_id: int, docx_path: str, line_user_id: str) -> str:
        """
        1. Save DOCX document record
        2. Trigger n8n to convert to PDF
        3. Deliver both files to user via LINE
        4. Return PDF path
        """
        self.logger.info("Exporting documents", trip_id=trip_id)

        # Save DOCX record
        docx_record = Document(
            trip_id=trip_id,
            format="docx",
            file_path=docx_path,
        )
        self.db.add(docx_record)
        await self.db.flush()

        pdf_path = docx_path.replace(".docx", ".pdf")

        # Trigger n8n workflow (DOCX → PDF conversion)
        if settings.n8n_enabled:
            pdf_path = await self._trigger_n8n_conversion(
                trip_id, docx_path, line_user_id
            )
        else:
            # Local fallback: docx2pdf (Windows only)
            try:
                from docx2pdf import convert
                convert(docx_path, pdf_path)
                self.logger.info("Local PDF conversion done", path=pdf_path)
            except Exception as e:
                self.logger.warning("PDF conversion failed, delivering DOCX only", error=str(e))
                pdf_path = None

        # Save PDF record
        if pdf_path and os.path.exists(pdf_path):
            pdf_record = Document(
                trip_id=trip_id,
                format="pdf",
                file_path=pdf_path,
            )
            self.db.add(pdf_record)

        # Deliver files to LINE user
        await self._deliver_to_line(line_user_id, docx_path, pdf_path, trip_id)

        # Mark trip as done
        await self.db.execute(
            update(Trip).where(Trip.trip_id == trip_id).values(status="done")
        )

        self.logger.info("Export complete", trip_id=trip_id)
        return pdf_path or docx_path

    async def _trigger_n8n_conversion(
        self, trip_id: int, docx_path: str, line_user_id: str
    ) -> str:
        """
        POST to n8n webhook with trip_id and file paths.
        n8n handles DOCX→PDF and LINE delivery.
        Returns expected PDF path.
        """
        webhook_url = f"{settings.n8n_webhook_url}/convert-and-deliver"
        payload = {
            "trip_id": trip_id,
            "docx_path": docx_path,
            "line_user_id": line_user_id,
            "callback_secret": settings.n8n_callback_secret,
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(webhook_url, json=payload)
                resp.raise_for_status()
                result = resp.json()
                return result.get("pdf_path", docx_path.replace(".docx", ".pdf"))
        except Exception as e:
            self.logger.error("n8n trigger failed", error=str(e))
            return docx_path.replace(".docx", ".pdf")

    async def _deliver_to_line(
        self,
        line_user_id: str,
        docx_path: str,
        pdf_path: str | None,
        trip_id: int,
    ):
        """
        Push files and a completion message to the LINE user.
        LINE doesn't support direct file uploads via messaging API for documents,
        so we send a message with download instructions.
        For actual file delivery, n8n handles it via LINE OA file sending.
        """
        result = await self.db.execute(
            select(Trip.trip_name).where(Trip.trip_id == trip_id)
        )
        trip_name = result.scalar_one_or_none() or "โปรแกรมทัวร์"

        message = (
            f"✅ สร้างโปรแกรมทัวร์เสร็จแล้วครับ!\n\n"
            f"🗺️ {trip_name}\n\n"
            f"📄 ดาวน์โหลด DOCX: /trips/{trip_id}/download\n"
            f"📄 ดาวน์โหลด PDF: /trips/{trip_id}/download/pdf"
        )

        headers = {
            "Authorization": f"Bearer {settings.line_access_token}",
            "Content-Type": "application/json",
        }
        body = {
            "to": line_user_id,
            "messages": [{"type": "text", "text": message}],
        }
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                await client.post(
                    "https://api.line.me/v2/bot/message/push",
                    headers=headers,
                    json=body,
                )
        except Exception as e:
            self.logger.error("LINE delivery failed", error=str(e))
