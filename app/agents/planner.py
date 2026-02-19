"""
app/agents/planner.py — Travel Planning Agent

Creates a structured day-by-day itinerary from extracted quotation data.
Saves results to the daily_itineraries table.
"""
import json
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import update

from app.agents.base import BaseAgent
from app.models import Trip, DailyItinerary, Flight, Hotel, Attraction, Meal
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

PLANNING_PROMPT_TEMPLATE = """
คุณเป็น Travel Planning Agent ผู้เชี่ยวชาญวางแผนทริปท่องเที่ยว

จากข้อมูลทริปต่อไปนี้ ให้สร้างตาราง itinerary แบบ day-by-day ที่สมบูรณ์:

ข้อมูลทริป:
{trip_data}

กฎ:
- จัดกิจกรรมให้เหมาะสมตามเมืองและเวลาเดินทาง
- วันแรกและวันสุดท้ายมักเป็นวันเดินทาง
- เรียงกิจกรรมจากเช้าไปเย็น
- รวม Optional Tours ที่มีในข้อมูล

ส่งกลับเป็น JSON เท่านั้น รูปแบบ:
{{
  "days": [
    {{
      "day": 1,
      "city": "กรุงเทพฯ → ปักกิ่ง",
      "theme": "ออกเดินทาง",
      "activities": [
        {{"time": "17:40", "description": "ออกเดินทางจากสนามบินสุวรรณภูมิ โดยสาย VietJet Air เที่ยวบิน VZ3690"}},
        {{"time": "22:40", "description": "เดินทางถึงสนามบินปักกิ่ง"}}
      ],
      "meals": {{"breakfast": false, "lunch": false, "dinner": true}},
      "hotel": "ชื่อโรงแรม",
      "optional_tours": []
    }}
  ]
}}
"""


class TravelPlanningAgent(BaseAgent):
    """Builds a structured day-by-day itinerary from extracted data."""

    agent_name = "planner"

    def __init__(self, db: AsyncSession):
        super().__init__(db, model=settings.gemini_model_pro)

    async def plan(self, trip_id: int, extracted_data: dict) -> dict:
        """Generate and persist the day-by-day itinerary."""
        self.logger.info("Planning itinerary", trip_id=trip_id)

        prompt = PLANNING_PROMPT_TEMPLATE.format(
            trip_data=json.dumps(extracted_data, ensure_ascii=False, indent=2)
        )

        raw = await self.generate(prompt)
        itinerary = self._parse_json(raw)

        # Persist to DB
        await self._save_itinerary(trip_id, extracted_data, itinerary)

        # Update trip status
        await self.db.execute(
            update(Trip).where(Trip.trip_id == trip_id).values(status="planning")
        )

        self.logger.info("Planning complete", trip_id=trip_id, days=len(itinerary.get("days", [])))
        return itinerary

    async def _save_itinerary(self, trip_id: int, extracted: dict, itinerary: dict):
        """Save flights, hotels, daily itineraries, attractions, and meals."""
        # Flights
        for f in extracted.get("flights", []):
            flight = Flight(
                trip_id=trip_id,
                airline=extracted.get("airline"),
                flight_number=f.get("flight_number"),
                departure_airport=f.get("departure_airport"),
                arrival_airport=f.get("arrival_airport"),
            )
            self.db.add(flight)

        # Hotels
        for h in extracted.get("hotels", []):
            hotel = Hotel(
                trip_id=trip_id,
                hotel_name=h.get("hotel_name"),
                city=h.get("city"),
                star_rating=h.get("star_rating"),
            )
            self.db.add(hotel)

        # Daily itineraries
        for day in itinerary.get("days", []):
            day_record = DailyItinerary(
                trip_id=trip_id,
                day_number=day.get("day"),
                city=day.get("city"),
                activities=day.get("activities", []),
                notes=day.get("theme"),
            )
            self.db.add(day_record)
            await self.db.flush()

            # Meals
            meals = day.get("meals", {})
            for meal_type, included in meals.items():
                meal = Meal(
                    itinerary_id=day_record.itinerary_id,
                    day_number=day.get("day"),
                    meal_type=meal_type,
                    included=bool(included),
                )
                self.db.add(meal)

            # Optional tours as attractions
            for opt in day.get("optional_tours", []):
                attr = Attraction(
                    itinerary_id=day_record.itinerary_id,
                    attraction_name=opt.get("name"),
                    is_optional=True,
                    optional_price=opt.get("price_thb"),
                )
                self.db.add(attr)

        await self.db.flush()

    def _parse_json(self, text: str) -> dict:
        text = text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text.strip().rstrip("```"))
