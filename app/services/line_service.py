"""
app/services/line_service.py — LINE Messaging API helper
Wraps the line-bot-sdk for sending messages, Flex Messages, and downloading files.
"""
import structlog
import httpx
from linebot.v3 import WebhookHandler
from linebot.v3.messaging import (
    AsyncApiClient, AsyncMessagingApi, Configuration,
    ReplyMessageRequest, TextMessage, FlexMessage,
)
from linebot.v3.messaging.models import FlexContainer
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

_config = Configuration(access_token=settings.line_access_token)
_client = AsyncApiClient(_config)
line_api = AsyncMessagingApi(_client)
webhook_handler = WebhookHandler(settings.line_channel_secret)


class LineService:
    """Sends messages / files back to users via LINE."""

    async def send_text(self, reply_token: str, text: str):
        """Reply with a plain text message."""
        try:
            await line_api.reply_message(
                ReplyMessageRequest(
                    reply_token=reply_token,
                    messages=[TextMessage(text=text)],
                )
            )
        except Exception as e:
            logger.error("send_text failed", error=str(e))

    async def send_flex(self, reply_token: str, alt_text: str, flex_content: dict):
        """Reply with a Flex Message (rich card)."""
        try:
            await line_api.reply_message(
                ReplyMessageRequest(
                    reply_token=reply_token,
                    messages=[
                        FlexMessage(
                            alt_text=alt_text,
                            contents=FlexContainer.from_dict(flex_content),
                        )
                    ],
                )
            )
        except Exception as e:
            logger.error("send_flex failed", error=str(e))

    async def download_file(self, message_id: str) -> bytes:
        """Download a file (image/PDF) from LINE servers."""
        url = f"https://api-data.line.me/v2/bot/message/{message_id}/content"
        headers = {"Authorization": f"Bearer {settings.line_access_token}"}
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers, timeout=60)
            resp.raise_for_status()
            return resp.content

    def build_override_flex(self, extracted_data: dict) -> dict:
        """
        Build a Flex Message card letting users review & correct extracted trip data.
        Returns the Flex Message container dict.
        """
        trip_name = extracted_data.get("trip_name", "ทริปใหม่")
        days = extracted_data.get("duration_days", "?")
        nights = extracted_data.get("duration_nights", "?")
        destination = extracted_data.get("destination", "?")
        airline = extracted_data.get("airline", "")

        # Hotel names
        hotels = extracted_data.get("hotels", [])
        if isinstance(hotels, list) and hotels:
            # Support both {"hotel_name": "..."} and plain strings
            hotel_names = [
                h.get("hotel_name", str(h)) if isinstance(h, dict) else str(h)
                for h in hotels
            ]
            hotels_text = ", ".join(hotel_names[:3])
            if len(hotel_names) > 3:
                hotels_text += f" +{len(hotel_names) - 3} อื่นๆ"
        else:
            hotels_text = "ยังไม่ระบุ"

        # Optional tours count
        optional_count = 0
        for day in extracted_data.get("daily_itinerary", []):
            optional_count += len(day.get("optional_tours", []))
        opt_override = extracted_data.get("optional_override", [])
        if opt_override:
            optional_count = len(opt_override)

        # Body contents
        body_contents = [
            {"type": "text", "text": f"🗺️ {trip_name}", "weight": "bold", "size": "md", "wrap": True},
            {"type": "text", "text": f"📍 {destination}", "size": "sm", "color": "#555555"},
            {"type": "text", "text": f"📅 {days} วัน {nights} คืน", "size": "sm", "color": "#555555"},
        ]
        if airline:
            body_contents.append(
                {"type": "text", "text": f"✈️ {airline}", "size": "sm", "color": "#555555"}
            )
        body_contents += [
            {"type": "separator"},
            {"type": "text", "text": f"🏨 โรงแรม: {hotels_text}", "size": "sm", "wrap": True, "color": "#333333"},
        ]
        if optional_count:
            body_contents.append(
                {"type": "text", "text": f"⭐ Optional Tours: {optional_count} รายการ", "size": "sm", "color": "#333333"}
            )
        body_contents.append(
            {"type": "separator"}
        )
        body_contents.append(
            {"type": "text", "text": "กรุณาตรวจสอบข้อมูลและดำเนินการต่อ:", "size": "sm", "wrap": True, "color": "#666666"}
        )

        return {
            "type": "bubble",
            "header": {
                "type": "box",
                "layout": "vertical",
                "contents": [
                    {"type": "text", "text": "✅ ข้อมูลที่ดึงได้", "weight": "bold", "size": "lg", "color": "#ffffff"},
                ],
                "backgroundColor": "#1E88E5",
                "paddingAll": "12px",
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "spacing": "md",
                "contents": body_contents,
            },
            "footer": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    {
                        "type": "button",
                        "action": {
                            "type": "postback",
                            "label": "✅ ยืนยัน — สร้างโปรแกรมทัวร์",
                            "data": "action=confirm_extraction",
                        },
                        "style": "primary",
                        "color": "#1E88E5",
                    },
                    {
                        "type": "button",
                        "action": {
                            "type": "postback",
                            "label": "✏️ แก้ไขจำนวนวัน",
                            "data": "action=edit_duration",
                        },
                        "style": "secondary",
                    },
                    {
                        "type": "button",
                        "action": {
                            "type": "postback",
                            "label": "🏨 แก้ไขโรงแรม",
                            "data": "action=edit_hotels",
                        },
                        "style": "secondary",
                    },
                    {
                        "type": "button",
                        "action": {
                            "type": "postback",
                            "label": "🎯 แก้ไข Optional Tour",
                            "data": "action=edit_optionals",
                        },
                        "style": "secondary",
                    },
                ],
            },
        }


