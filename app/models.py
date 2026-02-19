"""
app/models.py — SQLAlchemy ORM models mirroring the PostgreSQL schema
"""
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, Date, Numeric,
    ForeignKey, TIMESTAMP, JSON
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from app.database import Base
import uuid


class User(Base):
    __tablename__ = "users"

    user_id             = Column(Integer, primary_key=True, index=True)
    line_user_id        = Column(String(50), unique=True, index=True)
    username            = Column(String(255))
    email               = Column(String(255))
    language_preference = Column(String(10), default="th")
    created_at          = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at          = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())

    trips    = relationship("Trip", back_populates="user")
    memories = relationship("AgentMemory", back_populates="user")
    sessions = relationship("Session", back_populates="user")


class Trip(Base):
    __tablename__ = "trips"

    trip_id                 = Column(Integer, primary_key=True, index=True)
    user_id                 = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    trip_name               = Column(String(255), nullable=False)
    destination             = Column(String(255))
    start_date              = Column(Date)
    end_date                = Column(Date)
    duration_days           = Column(Integer, default=1)
    duration_nights         = Column(Integer, default=0)
    status                  = Column(String(50), default="extracting")
    quotation_document_path = Column(String(500))
    raw_extracted_json      = Column(JSONB)
    override_json           = Column(JSONB)
    created_at              = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at              = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())

    user            = relationship("User", back_populates="trips")
    itineraries     = relationship("DailyItinerary", back_populates="trip", cascade="all, delete")
    flights         = relationship("Flight", back_populates="trip", cascade="all, delete")
    hotels          = relationship("Hotel", back_populates="trip", cascade="all, delete")
    pricing         = relationship("Pricing", back_populates="trip", cascade="all, delete")
    documents       = relationship("Document", back_populates="trip", cascade="all, delete")


class DailyItinerary(Base):
    __tablename__ = "daily_itineraries"

    itinerary_id = Column(Integer, primary_key=True, index=True)
    trip_id      = Column(Integer, ForeignKey("trips.trip_id"), nullable=False)
    day_number   = Column(Integer, nullable=False)
    city         = Column(String(255))
    activities   = Column(JSONB)
    notes        = Column(Text)
    created_at   = Column(TIMESTAMP(timezone=True), server_default=func.now())

    trip        = relationship("Trip", back_populates="itineraries")
    attractions = relationship("Attraction", back_populates="itinerary", cascade="all, delete")
    meals       = relationship("Meal", back_populates="itinerary", cascade="all, delete")


class Flight(Base):
    __tablename__ = "flights"

    flight_id         = Column(Integer, primary_key=True)
    trip_id           = Column(Integer, ForeignKey("trips.trip_id"), nullable=False)
    airline           = Column(String(100))
    flight_number     = Column(String(20))
    departure_airport = Column(String(10))
    arrival_airport   = Column(String(10))
    departure_time    = Column(TIMESTAMP(timezone=True))
    arrival_time      = Column(TIMESTAMP(timezone=True))
    seat_class        = Column(String(50))
    created_at        = Column(TIMESTAMP(timezone=True), server_default=func.now())

    trip = relationship("Trip", back_populates="flights")


class Hotel(Base):
    __tablename__ = "hotels"

    hotel_id       = Column(Integer, primary_key=True)
    trip_id        = Column(Integer, ForeignKey("trips.trip_id"), nullable=False)
    hotel_name     = Column(String(255))
    address        = Column(Text)
    city           = Column(String(255))
    star_rating    = Column(Integer)
    check_in_date  = Column(Date)
    check_out_date = Column(Date)
    room_type      = Column(String(100))
    created_at     = Column(TIMESTAMP(timezone=True), server_default=func.now())

    trip = relationship("Trip", back_populates="hotels")


class Attraction(Base):
    __tablename__ = "attractions"

    attraction_id    = Column(Integer, primary_key=True)
    itinerary_id     = Column(Integer, ForeignKey("daily_itineraries.itinerary_id"), nullable=False)
    attraction_name  = Column(String(255))
    description      = Column(Text)
    thai_description = Column(Text)
    location         = Column(String(255))
    category         = Column(String(100))
    is_optional      = Column(Boolean, default=False)
    optional_price   = Column(Numeric(10, 2))
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())

    itinerary = relationship("DailyItinerary", back_populates="attractions")


class Meal(Base):
    __tablename__ = "meals"

    meal_id      = Column(Integer, primary_key=True)
    itinerary_id = Column(Integer, ForeignKey("daily_itineraries.itinerary_id"), nullable=False)
    day_number   = Column(Integer, nullable=False)
    meal_type    = Column(String(20))
    description  = Column(Text)
    included     = Column(Boolean, default=True)
    created_at   = Column(TIMESTAMP(timezone=True), server_default=func.now())

    itinerary = relationship("DailyItinerary", back_populates="meals")


class Pricing(Base):
    __tablename__ = "pricing"

    pricing_id               = Column(Integer, primary_key=True)
    trip_id                  = Column(Integer, ForeignKey("trips.trip_id"), nullable=False)
    travel_date              = Column(Date)
    price_2_3_pax            = Column(Numeric(10, 2))
    price_additional_person  = Column(Numeric(10, 2))
    surcharge_note           = Column(Text)
    created_at               = Column(TIMESTAMP(timezone=True), server_default=func.now())

    trip = relationship("Trip", back_populates="pricing")


class Document(Base):
    __tablename__ = "documents"

    document_id  = Column(Integer, primary_key=True)
    trip_id      = Column(Integer, ForeignKey("trips.trip_id"), nullable=False)
    format       = Column(String(10), nullable=False)
    file_path    = Column(String(500))
    generated_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    delivered    = Column(Boolean, default=False)
    delivered_at = Column(TIMESTAMP(timezone=True))

    trip = relationship("Trip", back_populates="documents")


class Agent(Base):
    __tablename__ = "agents"

    agent_id   = Column(Integer, primary_key=True)
    agent_name = Column(String(100), unique=True)
    agent_type = Column(String(50))
    description = Column(Text)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    memories = relationship("AgentMemory", back_populates="agent")


class AgentMemory(Base):
    __tablename__ = "agent_memory"

    memory_id     = Column(Integer, primary_key=True)
    agent_id      = Column(Integer, ForeignKey("agents.agent_id"), nullable=False)
    user_id       = Column(Integer, ForeignKey("users.user_id"))
    trip_id       = Column(Integer, ForeignKey("trips.trip_id"))
    memory_type   = Column(String(20), nullable=False)   # working|procedural|semantic|episodic
    content       = Column(JSONB, nullable=False)
    embedding     = Column(Vector(768))                  # Gemini text-embedding-004 dim
    created_at    = Column(TIMESTAMP(timezone=True), server_default=func.now())
    last_accessed = Column(TIMESTAMP(timezone=True), server_default=func.now())
    ttl           = Column(Integer)
    is_archived   = Column(Boolean, default=False)

    agent = relationship("Agent", back_populates="memories")
    user  = relationship("User", back_populates="memories")


class Session(Base):
    __tablename__ = "sessions"

    session_id       = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id          = Column(Integer, ForeignKey("users.user_id"))
    trip_id          = Column(Integer, ForeignKey("trips.trip_id"))
    line_reply_token = Column(String(255))
    state            = Column(String(50), default="idle")
    context          = Column(JSONB, default=dict)
    created_at       = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at       = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())
    expires_at       = Column(TIMESTAMP(timezone=True))

    user = relationship("User", back_populates="sessions")
