"""
app/agents/extractor.py — Extraction Agent

Uses Gemini Vision to parse quotation documents (PDF pages / images)
and returns a structured JSON object matching the database schema.
"""
import json
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import update

from app.agents.base import BaseAgent
from app.models import Trip
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

EXTRACTION_PROMPT = """
คุณเป็น Extraction Agent ผู้เชี่ยวชาญในการดึงข้อมูลจากเอกสารใบเสนอราคาทัวร์

จากเอกสารนี้ ให้ดึงข้อมูลต่อไปนี้และส่งกลับในรูปแบบ JSON เท่านั้น (ไม่มีข้อความอื่น):

{
  "trip_name": "ชื่อทัวร์",
  "destination": "ประเทศ/เมืองหลัก",
  "duration_days": <จำนวนวัน int>,
  "duration_nights": <จำนวนคืน int>,
  "airline": "สายการบิน",
  "flights": [
    {
      "flight_number": "รหัสเที่ยวบิน",
      "departure_airport": "รหัสสนามบินต้นทาง",
      "arrival_airport": "รหัสสนามบินปลายทาง",
      "departure_time": "HH:MM",
      "arrival_time": "HH:MM",
      "day": <วันที่ int>
    }
  ],
  "hotels": [
    {
      "hotel_name": "ชื่อโรงแรม",
      "city": "เมือง",
      "star_rating": <int>,
      "check_in_day": <วันที่ int>,
      "check_out_day": <วันที่ int>
    }
  ],
  "daily_itinerary": [
    {
      "day": <int>,
      "city": "เมือง",
      "activities": ["กิจกรรม 1", "กิจกรรม 2"],
      "meals": {
        "breakfast": <true/false>,
        "lunch": <true/false>,
        "dinner": <true/false>
      },
      "optional_tours": [
        {"name": "ชื่อ Optional Tour", "price_thb": <int>}
      ]
    }
  ],
  "pricing": [
    {
      "travel_date": "YYYY-MM-DD",
      "price_2_3_pax": <int>,
      "price_additional_person": <int>
    }
  ],
  "inclusions": ["รายการที่รวม"],
  "exclusions": ["รายการที่ไม่รวม"]
}

ดึงข้อมูลให้ครบถ้วนที่สุดเท่าที่มีในเอกสาร หากข้อมูลใดไม่มีให้ใส่ null
"""


class ExtractionAgent(BaseAgent):
    """Parses quotation documents using Gemini Vision."""

    agent_name = "extractor"

    def __init__(self, db: AsyncSession):
        super().__init__(db, model=settings.gemini_model_pro)

    async def extract(self, file_bytes: bytes, mime_type: str, trip_id: int) -> dict:
        """
        Extract structured data from a quotation document.
        Returns the extracted dict and updates the Trip record.
        """
        self.logger.info("Starting extraction", trip_id=trip_id, mime=mime_type)

        try:
            # Use Gemini Vision for images / PDF pages
            raw_response = await self.generate_with_image(
                EXTRACTION_PROMPT, file_bytes, mime_type
            )

            # Parse JSON from response
            extracted = self._parse_json(raw_response)

        except Exception as e:
            self.logger.error("Extraction failed", error=str(e), trip_id=trip_id)
            extracted = {
                "trip_name": "ไม่สามารถดึงข้อมูลได้",
                "destination": None,
                "duration_days": 1,
                "duration_nights": 0,
                "error": str(e),
            }

        # Persist extracted data to the trip record
        await self.db.execute(
            update(Trip)
            .where(Trip.trip_id == trip_id)
            .values(
                raw_extracted_json=extracted,
                trip_name=extracted.get("trip_name", "ทริปใหม่"),
                destination=extracted.get("destination"),
                duration_days=extracted.get("duration_days", 1),
                duration_nights=extracted.get("duration_nights", 0),
                status="awaiting_review",
            )
        )

        self.logger.info("Extraction complete", trip_id=trip_id, trip_name=extracted.get("trip_name"))
        return extracted

    def _parse_json(self, response_text: str) -> dict:
        """Extract JSON block from Gemini response text."""
        text = response_text.strip()
        # Remove markdown code fences if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        text = text.strip().rstrip("```").strip()
        return json.loads(text)
