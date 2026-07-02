"""
B Scout — Room Manager
In-memory pub/sub room system using asyncio.Queue for SSE broadcasting.
"""
from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from core.logging import get_logger

logger = get_logger("room_manager")


# ---------------------------------------------------------------------------
# Room Message
# ---------------------------------------------------------------------------
@dataclass
class RoomMessage:
    id: str
    sender: str
    role: Literal["agent", "user", "system"]
    content: str
    timestamp: str
    type: Literal["text", "status", "data", "orchestration", "error"]
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from fastapi.encoders import jsonable_encoder
        
        return {
            "id": self.id,
            "sender": self.sender,
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp,
            "type": self.type,
            "data": jsonable_encoder(self.data),
        }

    @classmethod
    def make(
        cls,
        sender: str,
        role: str,
        content: str,
        msg_type: str,
        data: dict | None = None,
    ) -> "RoomMessage":
        return cls(
            id=str(uuid.uuid4()),
            sender=sender,
            role=role,  # type: ignore[arg-type]
            content=content,
            timestamp=datetime.now(timezone.utc).isoformat(),
            type=msg_type,  # type: ignore[arg-type]
            data=data or {},
        )


# ---------------------------------------------------------------------------
# Room
# ---------------------------------------------------------------------------
class Room:
    def __init__(self, room_id: str) -> None:
        self.room_id = room_id
        self.messages: list[RoomMessage] = []
        self.listeners: list[asyncio.Queue] = []
        self.participants: list[str] = []
        self.created_at = datetime.now(timezone.utc)
        self._lock = asyncio.Lock()

    async def add_participant(self, name: str) -> None:
        if name not in self.participants:
            self.participants.append(name)

    async def post_message(self, msg: RoomMessage) -> None:
        async with self._lock:
            self.messages.append(msg)
            payload = msg.to_dict()
        for queue in list(self.listeners):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                pass

    async def post_text(
        self,
        sender: str,
        role: str,
        content: str,
        data: dict | None = None,
    ) -> None:
        msg = RoomMessage.make(sender, role, content, "text", data)
        await self.post_message(msg)

    async def post_status(self, content: str, sender: str = "system") -> None:
        msg = RoomMessage.make(sender, "system", content, "status")
        await self.post_message(msg)

    async def post_data(self, sender: str, content: str, data: dict) -> None:
        msg = RoomMessage.make(sender, "agent", content, "data", data)
        await self.post_message(msg)

    async def post_orchestration_event(
        self,
        stage: str,
        content: str,
        from_agent: str = "",
        to_agents: list[str] | None = None,
        state: str = "active",
        data: dict | None = None,
    ) -> None:
        payload = {
            "stage": stage,
            "from_agent": from_agent,
            "to_agents": to_agents or [],
            "state": state,
            **(data or {}),
        }
        msg = RoomMessage.make("system", "system", content, "orchestration", payload)
        await self.post_message(msg)

    async def post_error(self, sender: str, content: str) -> None:
        msg = RoomMessage.make(sender, "system", content, "error")
        await self.post_message(msg)

    def get_history(self) -> list[dict[str, Any]]:
        return [m.to_dict() for m in self.messages]


# ---------------------------------------------------------------------------
# Room Manager
# ---------------------------------------------------------------------------
class RoomManager:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}
        self._lock = asyncio.Lock()

    async def get_or_create(self, room_id: str) -> Room:
        async with self._lock:
            if room_id not in self.rooms:
                self.rooms[room_id] = Room(room_id)
                logger.info("room_created", room_id=room_id)
            return self.rooms[room_id]

    def get(self, room_id: str) -> Room | None:
        return self.rooms.get(room_id)

    async def subscribe(self, room_id: str) -> asyncio.Queue:
        room = await self.get_or_create(room_id)
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        room.listeners.append(q)
        return q

    async def unsubscribe(self, room_id: str, queue: asyncio.Queue) -> None:
        room = self.rooms.get(room_id)
        if room and queue in room.listeners:
            room.listeners.remove(queue)

    async def cleanup_old_rooms(self, max_age_hours: int = 24) -> int:
        """Remove rooms older than max_age_hours."""
        cutoff = datetime.now(timezone.utc)
        to_remove = [
            rid for rid, room in self.rooms.items()
            if (cutoff - room.created_at).total_seconds() > max_age_hours * 3600
        ]
        async with self._lock:
            for rid in to_remove:
                del self.rooms[rid]
        return len(to_remove)


# ---------------------------------------------------------------------------
# Global singleton
# ---------------------------------------------------------------------------
_room_manager: RoomManager | None = None


def get_room_manager() -> RoomManager:
    global _room_manager
    if _room_manager is None:
        _room_manager = RoomManager()
    return _room_manager
