"""
app/agents/base.py — Base class for all agents
"""
import structlog
import google.generativeai as genai
from app.config import get_settings
from app.models import AgentMemory
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

settings = get_settings()
logger = structlog.get_logger(__name__)

# Configure Gemini SDK once
genai.configure(api_key=settings.gemini_api_key)


class BaseAgent:
    """Base agent providing Gemini client and memory helpers."""

    agent_name: str = "base"

    def __init__(self, db: AsyncSession, model: str | None = None):
        self.db = db
        self.model_name = model or settings.gemini_model_pro
        self.model = genai.GenerativeModel(self.model_name)
        self.logger = structlog.get_logger(self.__class__.__name__)

    async def generate(self, prompt: str, **kwargs) -> str:
        """Call Gemini and return the text response with retry."""
        from tenacity import retry, stop_after_attempt, wait_exponential

        @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
        async def _call():
            resp = await self.model.generate_content_async(prompt, **kwargs)
            return resp.text

        return await _call()

    async def generate_with_image(self, prompt: str, image_bytes: bytes, mime_type: str = "image/jpeg") -> str:
        """Call Gemini Vision with an image payload."""
        import google.generativeai as genai_vision
        model = genai_vision.GenerativeModel(settings.gemini_model_pro)
        image_part = {"mime_type": mime_type, "data": image_bytes}
        resp = await model.generate_content_async([prompt, image_part])
        return resp.text

    async def store_memory(
        self,
        agent_id: int,
        memory_type: str,
        content: dict,
        user_id: int | None = None,
        trip_id: int | None = None,
    ) -> AgentMemory:
        """Store a memory entry in the database."""
        mem = AgentMemory(
            agent_id=agent_id,
            user_id=user_id,
            trip_id=trip_id,
            memory_type=memory_type,
            content=content,
        )
        self.db.add(mem)
        await self.db.flush()
        return mem
