"""
B Scout — Rooms Router
SSE streaming, room creation, message history, and user messaging.
"""
from __future__ import annotations

import asyncio
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

from config import settings
from core.logging import get_logger
from schemas.session import SessionCreateRequest
from services.market_profile import build_market_profile
from services.room_manager import get_room_manager

router = APIRouter(prefix="/api/rooms", tags=["rooms"])
logger = get_logger("api.rooms")


# ---------------------------------------------------------------------------
# POST /api/rooms/create
# ---------------------------------------------------------------------------
@router.post("/create")
async def create_room(request: SessionCreateRequest):
    """Create a session, build market profile, launch agents."""
    print("create_room START")
    room_id = request.room_id or str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    room_manager = get_room_manager()
    print("Getting room")
    room = await room_manager.get_or_create(room_id)
    print("Room obtained")

    # Build market profile
    print("Building market profile")
    market_profile = await build_market_profile(
        location=f"{request.city}",
        user_locale=request.user_locale,
        user_country=request.user_country,
    )
    print("Market profile built")

    # Persist session to DB
    try:
        from database import AsyncSessionLocal
        from models.session import SessionModel

        print("Opening DB session")
        async with AsyncSessionLocal() as db:
            session = SessionModel(
                id=uuid.UUID(session_id),
                business_type=request.business_type,
                business_description=request.business_description,
                city=request.city,
                country_code=market_profile.country_code,
                status="running",
                market_profile=market_profile.to_dict(),
            )
            print("Adding to DB")
            db.add(session)
            print("Committing to DB")
            await db.commit()
            print("DB commit done")
    except Exception as exc:
        logger.warning("session_db_save_failed", error=str(exc)[:200])
        print(f"DB Error: {exc}")

    # Build context
    context = {
        "session_id": session_id,
        "room_id": room_id,
        "business_type": request.business_type,
        "business_description": request.business_description,
        "city": request.city,
        "market_profile": market_profile,
        "user_locale": request.user_locale,
        "user_country": request.user_country,
    }

    # Launch orchestrator in background
    async def run_orchestrator():
        try:
            from agents.orchestrator import OrchestratorAgent
            agent = OrchestratorAgent()
            await agent.run(room, context)
        except Exception as exc:
            logger.error("orchestrator_crashed", error=str(exc)[:300])
            await room.post_error("system", f"Agent pipeline error: {str(exc)[:200]}")

    asyncio.create_task(run_orchestrator())

    stream_url = f"/api/rooms/{room_id}/stream"
    return {
        "room_id": room_id,
        "session_id": session_id,
        "status": "started",
        "message": f"B Scout agents launched for {request.business_type} in {request.city}",
        "stream_url": stream_url,
    }


# ---------------------------------------------------------------------------
# GET /api/rooms/{room_id}/stream — SSE
# ---------------------------------------------------------------------------
@router.get("/{room_id}/stream")
async def stream_room(room_id: str, request: Request):
    """Server-Sent Events endpoint for real-time agent messages."""
    room_manager = get_room_manager()
    queue = await room_manager.subscribe(room_id)
    room = room_manager.get(room_id)

    async def event_generator():
        try:
            # Send catch-up messages first
            if room:
                for msg in room.get_history():
                    data = json.dumps(msg, ensure_ascii=False)
                    yield f"data: {data}\n\n"

            # Stream new messages
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=1.0)
                    data = json.dumps(msg, ensure_ascii=False)
                    yield f"data: {data}\n\n"
                except asyncio.TimeoutError:
                    # Heartbeat ping
                    yield ": ping\n\n"
        finally:
            await room_manager.unsubscribe(room_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ---------------------------------------------------------------------------
# GET /api/rooms/{room_id}/messages
# ---------------------------------------------------------------------------
@router.get("/{room_id}/messages")
async def get_messages(room_id: str):
    """Return full message history."""
    room_manager = get_room_manager()
    room = room_manager.get(room_id)
    if not room:
        return JSONResponse(status_code=404, content={"detail": "Room not found"})
    return {"messages": room.get_history(), "count": len(room.messages)}


# ---------------------------------------------------------------------------
# POST /api/rooms/{room_id}/messages
# ---------------------------------------------------------------------------
@router.post("/{room_id}/messages")
async def post_message(room_id: str, body: dict):
    """Accept user message and route to appropriate agent."""
    content = body.get("content", "").strip()
    if not content:
        return JSONResponse(status_code=422, content={"detail": "Content required"})

    room_manager = get_room_manager()
    room = room_manager.get(room_id)
    if not room:
        return JSONResponse(status_code=404, content={"detail": "Room not found"})

    # Post user message
    await room.post_text("User", "user", content)

    # Route by @mention
    agent_name = "Orchestrator"
    lower = content.lower()
    if "@location scout" in lower:
        agent_name = "Location Scout"
    elif "@competitor analyst" in lower:
        agent_name = "Competitor Analyst"
    elif "@business planner" in lower:
        agent_name = "Business Planner"

    # Build conversation context from last 12 messages
    history = room.get_history()[-12:]
    conversation = "\n".join(
        f"[{m['sender']}]: {m['content'][:300]}"
        for m in history
        if m["type"] in ("text", "status")
    )

    # Generate contextual reply
    async def generate_reply():
        try:
            from services.llm_router import get_llm_router
            router_llm = get_llm_router()
            reply_prompt = (
                f"You are the {agent_name} agent in B Scout. A user asks:\n\n"
                f"'{content}'\n\n"
                f"Recent conversation:\n{conversation}\n\n"
                f"Reply in 2-3 paragraphs. Be specific, helpful, and reference the research context."
            )
            result = await router_llm.complete(
                prompt=reply_prompt,
                agent_name=agent_name,
                max_tokens=600,
                temperature=0.7,
            )
            reply_text = result.text or f"[{agent_name}] I've received your question and am processing the research data. Please allow a moment."
            await room.post_text(
                sender=agent_name,
                role="agent",
                content=reply_text,
                data={"diagnostics": {
                    "provider": result.diagnostics.provider,
                    "model": result.diagnostics.model_name,
                    "latency_sec": result.diagnostics.latency_sec,
                    "cost_usd": result.diagnostics.cost_usd,
                }},
            )
        except Exception as exc:
            logger.error("reply_generation_failed", error=str(exc)[:200])
            await room.post_text(agent_name, "agent", f"[{agent_name}] Processing your question — please stand by.")

    asyncio.create_task(generate_reply())
    return {"status": "queued"}


# ---------------------------------------------------------------------------
# GET /api/rooms/{room_id}/pdf
# ---------------------------------------------------------------------------
@router.get("/{room_id}/pdf")
async def get_pdf(room_id: str):
    """Return generated PDF for a room/session."""
    import os
    # Find PDF by scanning reports dir
    reports_dir = settings.REPORTS_DIR
    if not os.path.exists(reports_dir):
        return JSONResponse(status_code=404, content={"detail": "No reports available"})

    for fn in os.listdir(reports_dir):
        if fn.endswith("_business_plan.pdf"):
            # Try to match room_id as prefix (session_id)
            pdf_path = os.path.join(reports_dir, fn)
            if os.path.exists(pdf_path):
                return FileResponse(
                    pdf_path,
                    media_type="application/pdf",
                    filename=fn,
                )

    return JSONResponse(status_code=404, content={"detail": "PDF not yet generated"})
