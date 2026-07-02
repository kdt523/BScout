"""
B Scout — Band REST API Client
Minimal client to interact with the Band platform for room management.
"""
from __future__ import annotations

import httpx
from config import settings
from core.logging import get_logger

logger = get_logger("services.band_client")


class BandClient:
    def __init__(self):
        self.base_url = settings.BAND_REST_URL
        self.api_key = settings.BAND_ORCHESTRATOR_KEY
        self.headers = {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json",
        }

    async def create_room(self, name: str) -> str | None:
        """Create a new chat room and return its ID."""
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self.base_url}/api/v1/chats",
                    headers=self.headers,
                    json={"name": name},
                    timeout=10.0,
                )
                if resp.status_code == 201:
                    data = resp.json()
                    return data.get("id")
                else:
                    logger.error("band_create_room_failed", status=resp.status_code, body=resp.text)
                    return None
        except Exception as e:
            logger.error("band_create_room_error", error=str(e))
            return None

    async def add_participant(self, room_id: str, participant_id: str) -> bool:
        """Add a participant to the room."""
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self.base_url}/api/v1/chats/{room_id}/participants",
                    headers=self.headers,
                    json={"participant_id": participant_id},
                    timeout=10.0,
                )
                if resp.status_code in (200, 201):
                    return True
                else:
                    logger.error("band_add_participant_failed", status=resp.status_code, body=resp.text)
                    return False
        except Exception as e:
            logger.error("band_add_participant_error", error=str(e))
            return False

    async def send_message(self, room_id: str, text: str) -> bool:
        """Send a message to the room."""
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self.base_url}/api/v1/chats/{room_id}/messages",
                    headers=self.headers,
                    json={"content": text, "type": "text"},
                    timeout=10.0,
                )
                if resp.status_code in (200, 201):
                    return True
                else:
                    logger.error("band_send_message_failed", status=resp.status_code, body=resp.text)
                    return False
        except Exception as e:
            logger.error("band_send_message_error", error=str(e))
            return False

band_client = BandClient()
