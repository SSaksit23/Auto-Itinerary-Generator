"""
app/routers/trips.py — REST endpoints for trip management
"""
import os
import asyncio
import subprocess
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models import Trip, Document
from app.config import get_settings

settings = get_settings()


class ConvertRequest(BaseModel):
    docx_path: str
    callback_secret: str

router = APIRouter()


@router.get("")
async def list_trips(db: AsyncSession = Depends(get_db)):
    """List all trips (dev/admin use)."""
    result = await db.execute(select(Trip).order_by(Trip.created_at.desc()).limit(50))
    trips = result.scalars().all()
    return [
        {
            "trip_id": t.trip_id,
            "trip_name": t.trip_name,
            "destination": t.destination,
            "duration_days": t.duration_days,
            "status": t.status,
            "created_at": t.created_at,
        }
        for t in trips
    ]


@router.get("/{trip_id}")
async def get_trip(trip_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific trip by ID."""
    result = await db.execute(select(Trip).where(Trip.trip_id == trip_id))
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip


@router.get("/{trip_id}/status")
async def get_trip_status(trip_id: int, db: AsyncSession = Depends(get_db)):
    """Check current processing status of a trip."""
    result = await db.execute(
        select(Trip.trip_id, Trip.trip_name, Trip.status).where(Trip.trip_id == trip_id)
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="Trip not found")
    return {"trip_id": row.trip_id, "trip_name": row.trip_name, "status": row.status}


@router.get("/{trip_id}/download")
async def download_trip_docx(trip_id: int, db: AsyncSession = Depends(get_db)):
    """Download the generated DOCX travel program."""
    result = await db.execute(
        select(Document)
        .where(Document.trip_id == trip_id, Document.format == "docx")
        .order_by(Document.generated_at.desc())
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="DOCX not yet generated for this trip")
    if not os.path.exists(doc.file_path):
        raise HTTPException(status_code=404, detail="File not found on server")
    filename = f"trip_{trip_id}_program.docx"
    return FileResponse(
        path=doc.file_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename,
    )


@router.get("/{trip_id}/download/pdf")
async def download_trip_pdf(trip_id: int, db: AsyncSession = Depends(get_db)):
    """Download the generated PDF travel program."""
    result = await db.execute(
        select(Document)
        .where(Document.trip_id == trip_id, Document.format == "pdf")
        .order_by(Document.generated_at.desc())
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="PDF not yet generated for this trip")
    if not os.path.exists(doc.file_path):
        raise HTTPException(status_code=404, detail="File not found on server")
    filename = f"trip_{trip_id}_program.pdf"
    return FileResponse(
        path=doc.file_path,
        media_type="application/pdf",
        filename=filename,
    )


@router.post("/{trip_id}/convert")
async def convert_trip_to_pdf(
    trip_id: int,
    body: ConvertRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Internal endpoint called by n8n to convert DOCX → PDF via LibreOffice.
    Validates callback_secret, runs soffice, saves PDF Document record.
    """
    if body.callback_secret != settings.n8n_callback_secret:
        raise HTTPException(status_code=403, detail="Invalid callback secret")

    # Verify trip exists
    result = await db.execute(select(Trip.trip_id).where(Trip.trip_id == trip_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Trip not found")

    docx_path = body.docx_path
    if not os.path.exists(docx_path):
        raise HTTPException(status_code=404, detail=f"DOCX not found: {docx_path}")

    output_dir = os.path.dirname(docx_path)
    pdf_path = docx_path.replace(".docx", ".pdf")

    # Run LibreOffice headlessly
    try:
        proc = await asyncio.create_subprocess_exec(
            "soffice",
            "--headless",
            "--convert-to", "pdf",
            "--outdir", output_dir,
            docx_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)
        if proc.returncode != 0:
            raise RuntimeError(stderr.decode())
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail="LibreOffice (soffice) not found in container")
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="PDF conversion timed out")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Conversion failed: {e}")

    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF file was not created")

    # Save PDF document record (upsert-style: add if not already there)
    existing = await db.execute(
        select(Document).where(Document.trip_id == trip_id, Document.format == "pdf")
    )
    if not existing.scalar_one_or_none():
        db.add(Document(trip_id=trip_id, format="pdf", file_path=pdf_path))
        await db.flush()

    return {"status": "ok", "pdf_path": pdf_path}
