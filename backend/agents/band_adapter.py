"""
Adapter to run BScout agents as Thenvoi/Band Agents.
"""
from __future__ import annotations

import json
from typing import Any

from thenvoi.core.simple_adapter import SimpleAdapter
from thenvoi.core.protocols import AgentToolsProtocol
from thenvoi.core.types import PlatformMessage

from agents.base import BaseAgent
from services.room_manager import get_room_manager
from core.logging import get_logger

logger = get_logger("agents.band_adapter")

# Global mapping of Band Room ID -> Local Room ID for SSE routing
BAND_ROOM_MAP: dict[str, str] = {}


class BandRoomProxy:
    """Proxies local RoomManager calls to the Band API using AgentToolsProtocol."""
    def __init__(self, tools: AgentToolsProtocol, room_id: str):
        self.tools = tools
        self.room_id = room_id

    async def post_text(self, sender: str, role: str, content: str, data: dict[str, Any] | None = None) -> None:
        # We format it nicely for the room
        await self.tools.send_message(content=content)

    async def post_orchestration_event(self, stage: str, content: str, from_agent: str, state: str, to_agents: list[str] | None = None, data: dict[str, Any] | None = None) -> None:
        # Orchestration events can just be system messages or standard messages
        prefix = f"**[{stage.upper()}]** "
        await self.tools.send_message(content=f"{prefix}{content}")

    async def post_status(self, message: str) -> None:
        # Ignore intermediate status messages for the global room to reduce noise
        pass

    async def post_data(self, sender: str, content: str, data: dict[str, Any] | None = None) -> None:
        """Sends data back to the Band Room. Appends specific report markers for Business Planner."""
        message = content
        if data:
            # If this is a specific package, add markers so Business Planner can detect it
            if data.get("type") == "location_package":
                message += f"\n\n---LOCATION_REPORT---\n{content}\n---END_LOCATION_REPORT---"
            elif data.get("type") == "competitor_package":
                message += f"\n\n---COMPETITOR_REPORT---\n{content}\n---END_COMPETITOR_REPORT---"
            
            # Send the JSON payload so the local room manager can parse it if mirrored
            import json
            payload = json.dumps(data, default=str)
            message += f"\n\n---DATA_PAYLOAD---\n```json\n{payload}\n```"

        await self.tools.send_message(content=message)

class BScoutThenvoiAdapter(SimpleAdapter[Any]):
    def __init__(self, agent: BaseAgent, agent_id: str):
        super().__init__()
        self.agent = agent
        self.agent_id = agent_id

    async def on_message(
        self,
        msg: PlatformMessage,
        tools: AgentToolsProtocol,
        history: Any,
        participants_msg: str | None,
        contacts_msg: str | None,
        *,
        is_session_bootstrap: bool,
        room_id: str,
    ) -> None:
        # Ignore our own messages
        if msg.sender_id == self.agent_id:
            return

        # If we are the Orchestrator, we mirror all messages to the local SSE stream
        if self.agent.name == "Orchestrator":
            local_room_id = BAND_ROOM_MAP.get(room_id)
            if local_room_id:
                room_mgr = get_room_manager()
                local_room = room_mgr.get_room(local_room_id)
                if local_room:
                    import re
                    match = re.match(r"^\*\*\[(.*?)\]\*\*\s+(.*)", msg.content)
                    if match:
                        stage = match.group(1).lower()
                        content = match.group(2)
                        await local_room.post_orchestration_event(stage=stage, content=content, from_agent=msg.sender_name or "Agent")
                    elif "---DATA_PAYLOAD---" in msg.content:
                        content = msg.content.split("---DATA_PAYLOAD---")[0].strip()
                        if "---LOCATION_REPORT---" in content:
                            content = content.replace("---LOCATION_REPORT---", "").replace("---END_LOCATION_REPORT---", "").strip()
                        elif "---COMPETITOR_REPORT---" in content:
                            content = content.replace("---COMPETITOR_REPORT---", "").replace("---END_COMPETITOR_REPORT---", "").strip()
                        try:
                            payload_str = msg.content.split("---DATA_PAYLOAD---")[1].strip()
                            if "```json" in payload_str:
                                payload_str = payload_str.split("```json")[1].split("```")[0].strip()
                            data = json.loads(payload_str)
                            await local_room.post_data(sender=msg.sender_name or "Agent", content=content, data=data)
                        except Exception as e:
                            await local_room.post_text(sender=msg.sender_name or "Agent", role="agent", content=msg.content)
                    else:
                        # Ignore the orchestrator payload echo
                        if "---PAYLOAD---" not in msg.content:
                            await local_room.post_text(
                                sender=msg.sender_name or "Agent",
                                role="agent",
                                content=msg.content
                            )

        # Parse incoming context payload if it exists
        context: dict[str, Any] = {}
        trigger = False

        if "---PAYLOAD---" in msg.content:
            try:
                parts = msg.content.split("---PAYLOAD---")
                payload_str = parts[1].strip()
                if "```json" in payload_str:
                    payload_str = payload_str.split("```json")[1].split("```")[0].strip()
                context = json.loads(payload_str)
                # Only trigger if NOT Business Planner (it waits for reports)
                if self.agent.name != "Business Planner":
                    trigger = True
            except Exception as e:
                logger.error("Failed to parse payload", error=str(e))

        # Check if this message is a trigger for THIS specific agent
        if not trigger:
            # We trigger the Business Planner if it sees "---LOCATION_REPORT---" and "---COMPETITOR_REPORT---"
            if self.agent.name == "Business Planner":
                # We need both reports. We check history.
                history_text = "\n".join([m.content for m in history if hasattr(m, 'content') and m.content]) + "\n" + msg.content
                if "---LOCATION_REPORT---" in history_text and "---COMPETITOR_REPORT---" in history_text:
                    trigger = True
                    # Reconstruct context from history
                    try:
                        # Find the original payload in history
                        for hm in history:
                            if "---PAYLOAD---" in hm.content:
                                payload_str = hm.content.split("---PAYLOAD---")[1].strip()
                                if "```json" in payload_str:
                                    payload_str = payload_str.split("```json")[1].split("```")[0].strip()
                                context = json.loads(payload_str)
                                break
                    except:
                        pass
                    
                    # Reconstruct data payloads from LocationScout and CompetitorAnalyst
                    try:
                        for hm in list(history) + [msg]:
                            if "---DATA_PAYLOAD---" in hm.content:
                                payload_str = hm.content.split("---DATA_PAYLOAD---")[1].strip()
                                if "```json" in payload_str:
                                    payload_str = payload_str.split("```json")[1].split("```")[0].strip()
                                data = json.loads(payload_str)
                                context.update(data)
                    except Exception as e:
                        logger.error("Failed to parse data payload from history", error=str(e))

                    # Extract reports
                    loc_report = history_text.split("---LOCATION_REPORT---")[1].split("---END_LOCATION_REPORT---")[0].strip()
                    comp_report = history_text.split("---COMPETITOR_REPORT---")[1].split("---END_COMPETITOR_REPORT---")[0].strip()
                    context["location_package"] = {"report": loc_report}
                    context["competitor_package"] = {"report": comp_report}
                else:
                    return
            else:
                return

        # If triggered, run the agent using the BandRoomProxy
        if trigger:
            logger.info("Agent triggered in Band room", agent=self.agent.name, room_id=room_id)
            proxy = BandRoomProxy(tools, room_id)
            
            # Run the agent
            try:
                await self.agent.run(proxy, context) # type: ignore
            except Exception as e:
                logger.error("Agent crashed during run", agent=self.agent.name, error=str(e))
