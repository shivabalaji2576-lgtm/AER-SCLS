"""In-app notification persistence and real-time WebSocket broadcasting."""

import asyncio
from typing import Any, Dict, List, Optional
from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.models import Notification


class WebSocketHub:
    """Tracks active WebSocket clients for live dashboard updates."""

    def __init__(self) -> None:
        self.connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.connections:
            self.connections.remove(websocket)

    async def broadcast(self, event_type: str, payload: Dict[str, Any]) -> None:
        dead: List[WebSocket] = []
        message = {"type": event_type, "payload": payload}
        for conn in list(self.connections):
            try:
                await conn.send_json(message)
            except Exception:
                dead.append(conn)
        for conn in dead:
            self.disconnect(conn)


ws_hub = WebSocketHub()


def create_notification(
    db: Session,
    *,
    title: str,
    message: str,
    category: str,
    severity: str = "info",
    target_role: Optional[str] = None,
    reference_type: Optional[str] = None,
    reference_id: Optional[str] = None,
) -> Notification:
    """Persist an in-app notification row."""
    notif = Notification(
        title=title,
        message=message,
        category=category,
        severity=severity,
        target_role=target_role,
        reference_type=reference_type,
        reference_id=str(reference_id) if reference_id is not None else None,
        is_read=False,
    )
    db.add(notif)
    db.flush()
    if ws_hub.connections:
        payload = {
            "id": notif.id,
            "title": title,
            "message": message,
            "category": category,
            "severity": severity,
        }
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(ws_hub.broadcast("notification", payload))
        except RuntimeError:
            pass
    return notif


async def emit_live_event(event_type: str, payload: Dict[str, Any]) -> None:
    """Broadcast a real-time event to connected dashboard WebSocket subscribers."""
    await ws_hub.broadcast(event_type, payload)
