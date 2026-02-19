"""
app/agents/content_creator.py — Content Creator Agent

Generates engaging Thai-language storytelling narratives for each day/city/attraction.
Uses Gemini Flash for speed and cost efficiency.
"""
import json
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.agents.base import BaseAgent
from app.models import DailyItinerary, Attraction
from app.config import get_settings

settings = get_settings()

CONTENT_PROMPT_TEMPLATE = """
คุณเป็น Content Creator Agent ผู้เชี่ยวชาญเขียนโปรแกรมทัวร์ภาษาไทยในสไตล์เล่าเรื่อง (storytelling)

สร้างเนื้อหาภาษาไทยที่น่าดึงดูดสำหรับวันที่ {day} ของทริป:

ข้อมูลวันนี้:
- เมือง: {city}
- กิจกรรม: {activities}
- Optional Tours: {optional_tours}

กฎการเขียน:
1. ใช้ภาษาไทยที่สวยงาม ชวนฝัน เหมาะกับโบรชัวร์ทัวร์
2. อธิบายสถานที่ท่องเที่ยวให้น่าสนใจ มีข้อมูลประวัติศาสตร์สั้นๆ
3. สร้างความตื่นเต้นและอยากไปเยือน
4. ความยาวกิจกรรมละ 2-3 ประโยค
5. สำหรับ Optional Tour ให้ระบุว่า "(ทัวร์เสริม ราคา XXX บาท)"

ส่งกลับเป็น JSON:
{{
  "day_intro": "ประโยคเปิดวัน",
  "activities": [
    {{
      "time": "HH:MM",
      "description_thai": "บรรยายกิจกรรมภาษาไทย"
    }}
  ],
  "optional_tours": [
    {{
      "name": "ชื่อ",
      "description_thai": "บรรยายภาษาไทย",
      "price_thb": <int>
    }}
  ]
}}
"""


class ContentCreatorAgent(BaseAgent):
    """Generates Thai storytelling content for each itinerary day."""

    agent_name = "content_creator"

    def __init__(self, db: AsyncSession):
        # Use Flash model for cost efficiency on content generation
        super().__init__(db, model=settings.gemini_model_flash)

    async def create_content(self, trip_id: int, itinerary: dict) -> dict:
        """Generate Thai content for every day in the itinerary."""
        self.logger.info("Creating Thai content", trip_id=trip_id)

        content_by_day = {}

        for day in itinerary.get("days", []):
            day_num = day.get("day")
            prompt = CONTENT_PROMPT_TEMPLATE.format(
                day=day_num,
                city=day.get("city", ""),
                activities=json.dumps(day.get("activities", []), ensure_ascii=False),
                optional_tours=json.dumps(day.get("optional_tours", []), ensure_ascii=False),
            )

            raw = await self.generate(prompt)
            day_content = self._parse_json(raw)
            content_by_day[day_num] = day_content

            # Update thai_description on existing attraction records
            await self._update_attraction_descriptions(trip_id, day_num, day_content)

        self.logger.info("Content creation complete", trip_id=trip_id, days=len(content_by_day))
        return {"days": content_by_day}

    async def _update_attraction_descriptions(
        self, trip_id: int, day_num: int, day_content: dict
    ):
        """Write generated Thai descriptions back to the attractions table."""
        result = await self.db.execute(
            select(DailyItinerary)
            .where(DailyItinerary.trip_id == trip_id)
            .where(DailyItinerary.day_number == day_num)
        )
        itin = result.scalar_one_or_none()
        if not itin:
            return

        for opt in day_content.get("optional_tours", []):
            result = await self.db.execute(
                select(Attraction)
                .where(Attraction.itinerary_id == itin.itinerary_id)
                .where(Attraction.attraction_name == opt.get("name"))
            )
            attr = result.scalar_one_or_none()
            if attr:
                attr.thai_description = opt.get("description_thai", "")

    def _parse_json(self, text: str) -> dict:
        text = text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        try:
            return json.loads(text.strip().rstrip("```"))
        except json.JSONDecodeError:
            return {"activities": [], "optional_tours": []}
