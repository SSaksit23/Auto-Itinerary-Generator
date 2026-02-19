"""
app/services/session_service.py — Manage per-user LINE conversation sessions
"""
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.models import Session, User
from datetime import datetime, timedelta, timezone
import uuid

logger = structlog.get_logger(__name__)


class SessionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_or_create_user(self, line_user_id: str) -> User:
        """Find or create a User record for the given LINE user ID."""
        result = await self.db.execute(
            select(User).where(User.line_user_id == line_user_id)
        )
        user = result.scalar_one_or_none()
        if not user:
            user = User(line_user_id=line_user_id)
            self.db.add(user)
            await self.db.flush()
            logger.info("New user created", line_user_id=line_user_id)
        return user

    async def get_active_session(self, user_id: int) -> Session | None:
        """Get the most recent non-expired session for a user."""
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(Session)
            .where(Session.user_id == user_id)
            .where(Session.expires_at > now)
            .order_by(Session.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def create_session(self, user_id: int, trip_id: int | None = None) -> Session:
        """Create a new session for a user."""
        session = Session(
            session_id=uuid.uuid4(),
            user_id=user_id,
            trip_id=trip_id,
            state="idle",
            context={},
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        self.db.add(session)
        await self.db.flush()
        return session

    async def update_session_state(
        self,
        session_id: uuid.UUID,
        state: str,
        context: dict | None = None,
    ):
        """Update the state (and optionally context) of a session."""
        values = {"state": state, "updated_at": datetime.now(timezone.utc)}
        if context is not None:
            values["context"] = context
        await self.db.execute(
            update(Session).where(Session.session_id == session_id).values(**values)
        )
