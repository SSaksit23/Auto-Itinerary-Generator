"""
app/agents/writer.py — Writer Agent

Assembles the final DOCX travel program document by populating the
GO1XNN-VZ004 template with all content from previous agents.
Uses python-docx for document manipulation.
"""
import os
import json
import shutil
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from app.agents.base import BaseAgent
from app.models import Trip, DailyItinerary, Flight, Hotel, Meal
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

TEMPLATE_FILE = "templates/GO1XNN-VZ004up17.02.26.docx"


class WriterAgent(BaseAgent):
    """Builds the final DOCX document from the GO1XNN-VZ004 template."""

    agent_name = "writer"

    def __init__(self, db: AsyncSession):
        super().__init__(db, model=settings.gemini_model_flash)

    async def write(
        self,
        trip_id: int,
        extracted_data: dict,
        itinerary: dict,
        content: dict,
    ) -> str:
        """
        Populate the DOCX template and return the output file path.
        """
        self.logger.info("Writing document", trip_id=trip_id)

        # Fetch full trip data from DB
        result = await self.db.execute(
            select(Trip).where(Trip.trip_id == trip_id)
        )
        trip = result.scalar_one()

        # Output path
        os.makedirs(settings.output_dir, exist_ok=True)
        output_path = f"{settings.output_dir}/trip_{trip_id}.docx"

        # Check if template exists
        if os.path.exists(TEMPLATE_FILE):
            doc = self._build_from_template(
                template_path=TEMPLATE_FILE,
                trip=trip,
                extracted=extracted_data,
                itinerary=itinerary,
                content=content,
                output_path=output_path,
            )
        else:
            # Build from scratch if template not yet in place
            doc = self._build_from_scratch(
                trip=trip,
                extracted=extracted_data,
                itinerary=itinerary,
                content=content,
            )

        doc.save(output_path)

        # Update trip status
        await self.db.execute(
            update(Trip).where(Trip.trip_id == trip_id).values(status="generating")
        )

        self.logger.info("Document written", path=output_path)
        return output_path

    def _build_from_template(
        self, template_path, trip, extracted, itinerary, content, output_path
    ) -> Document:
        """Copy the template then replace placeholder bookmarks/text."""
        shutil.copy2(template_path, output_path)
        doc = Document(output_path)

        replacements = {
            "{{TRIP_NAME}}": extracted.get("trip_name", trip.trip_name),
            "{{DURATION}}": f"{trip.duration_days} วัน {trip.duration_nights} คืน",
            "{{DESTINATION}}": extracted.get("destination", ""),
            "{{AIRLINE}}": extracted.get("airline", ""),
        }

        # Replace text tokens throughout the document
        for para in doc.paragraphs:
            for key, val in replacements.items():
                if key in para.text:
                    for run in para.runs:
                        run.text = run.text.replace(key, val)

        # Replace in tables too
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        for key, val in replacements.items():
                            if key in para.text:
                                for run in para.runs:
                                    run.text = run.text.replace(key, val)

        # Append day-by-day section
        self._append_itinerary_section(doc, itinerary, content)
        return doc

    def _build_from_scratch(self, trip, extracted, itinerary, content) -> Document:
        """Build a basic DOCX from scratch (fallback if no template)."""
        doc = Document()

        # Cover
        title = doc.add_heading(extracted.get("trip_name", trip.trip_name), level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        subtitle = doc.add_paragraph(
            f"{trip.duration_days} วัน {trip.duration_nights} คืน  |  {extracted.get('destination', '')}"
        )
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_page_break()

        # Itinerary table
        self._add_itinerary_table(doc, itinerary, content)

        doc.add_page_break()

        # Pricing table
        self._add_pricing_table(doc, extracted)

        doc.add_page_break()

        # Day-by-day details
        self._append_itinerary_section(doc, itinerary, content)

        return doc

    def _add_itinerary_table(self, doc: Document, itinerary: dict, content: dict):
        """Add the main itinerary summary table."""
        doc.add_heading("ตารางโปรแกรมทัวร์", level=1)
        days = itinerary.get("days", [])
        if not days:
            return

        table = doc.add_table(rows=1, cols=6)
        table.style = "Table Grid"
        headers = ["วันที่", "รายการ", "เช้า", "กลางวัน", "เย็น", "โรงแรม"]
        for i, hdr in enumerate(headers):
            cell = table.cell(0, i)
            cell.text = hdr
            cell.paragraphs[0].runs[0].bold = True

        for day in days:
            row = table.add_row().cells
            meals = day.get("meals", {})
            activities_text = "\n".join(
                f"{a.get('time', '')} {a.get('description', '')}"
                for a in day.get("activities", [])
            )

            # Use Thai content if available
            day_content = (content.get("days") or {}).get(day.get("day"), {})
            thai_activities = day_content.get("activities", [])
            if thai_activities:
                activities_text = "\n".join(
                    f"{a.get('time', '')} {a.get('description_thai', '')}"
                    for a in thai_activities
                )

            row[0].text = f"วันที่ {day.get('day')}"
            row[1].text = activities_text
            row[2].text = "✓" if meals.get("breakfast") else "-"
            row[3].text = "✓" if meals.get("lunch") else "-"
            row[4].text = "✓" if meals.get("dinner") else "-"
            row[5].text = day.get("hotel", "-")

    def _add_pricing_table(self, doc: Document, extracted: dict):
        """Add the pricing table."""
        pricing = extracted.get("pricing", [])
        if not pricing:
            return

        doc.add_heading("ตารางราคา", level=1)
        table = doc.add_table(rows=1, cols=3)
        table.style = "Table Grid"
        for i, h in enumerate(["วันเดินทาง", "ราคา (2-3 ท่าน)", "ท่านละ / เพิ่ม"]):
            cell = table.cell(0, i)
            cell.text = h
            cell.paragraphs[0].runs[0].bold = True

        for p in pricing:
            row = table.add_row().cells
            row[0].text = str(p.get("travel_date", ""))
            row[1].text = f"{p.get('price_2_3_pax', '-'):,} บาท" if p.get("price_2_3_pax") else "-"
            row[2].text = f"{p.get('price_additional_person', '-'):,} บาท" if p.get("price_additional_person") else "-"

    def _append_itinerary_section(self, doc: Document, itinerary: dict, content: dict):
        """Append the detailed day-by-day narrative section."""
        doc.add_heading("รายละเอียดโปรแกรม", level=1)

        for day in itinerary.get("days", []):
            day_num = day.get("day")
            day_content = (content.get("days") or {}).get(day_num, {})

            # Day header
            doc.add_heading(
                f"วันที่ {day_num} : {day.get('city', '')}",
                level=2,
            )

            # Day intro
            intro = day_content.get("day_intro", "")
            if intro:
                doc.add_paragraph(intro)

            # Activities
            activities = day_content.get("activities") or [
                {"time": a.get("time", ""), "description_thai": a.get("description", "")}
                for a in day.get("activities", [])
            ]
            for act in activities:
                time_str = act.get("time", "")
                desc = act.get("description_thai") or act.get("description", "")
                p = doc.add_paragraph(style="List Bullet")
                if time_str:
                    run = p.add_run(f"{time_str}  ")
                    run.bold = True
                p.add_run(desc)

            # Optional tours
            opt_tours = day_content.get("optional_tours") or day.get("optional_tours", [])
            if opt_tours:
                doc.add_paragraph("ทัวร์เสริม (Optional):", style="Heading 3")
                for opt in opt_tours:
                    name = opt.get("name", "")
                    price = opt.get("price_thb") or opt.get("optional_price", "")
                    thai_desc = opt.get("description_thai", "")
                    price_str = f"  (ราคา {price:,} บาท)" if isinstance(price, (int, float)) else ""
                    p = doc.add_paragraph(style="List Bullet")
                    run = p.add_run(f"⭐ {name}{price_str}")
                    run.bold = True
                    if thai_desc:
                        doc.add_paragraph(thai_desc)

            doc.add_paragraph("")  # spacing between days
