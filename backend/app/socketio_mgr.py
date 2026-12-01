import logging
from typing import Any, Optional
import socketio

from app.auth import decode_token
from app.config import get_settings

logger = logging.getLogger("agriconnect.socketio")
settings = get_settings()

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
    logger=False,
    engineio_logger=False,
)


@sio.event
async def connect(sid: str, environ: dict, auth: Optional[dict] = None):
    token = None
    if auth and isinstance(auth, dict):
        token = auth.get("token")
    if not token:
        query = environ.get("QUERY_STRING", "")
        for part in query.split("&"):
            if part.startswith("token="):
                token = part.split("=", 1)[1]
                break

    await sio.enter_room(sid, "ticker")

    if token:
        try:
            payload = decode_token(token)
            user_id = int(payload["sub"])
            role = payload.get("role", "farmer")
            await sio.save_session(sid, {"user_id": user_id, "role": role})
            await sio.enter_room(sid, f"user:{user_id}")
            await sio.enter_room(sid, f"role:{role}")
            logger.info("Socket connected sid=%s user=%s role=%s", sid, user_id, role)
            return True
        except Exception as exc:
            logger.warning("Socket auth failed sid=%s: %s", sid, exc)
            await sio.save_session(sid, {"user_id": None, "role": "guest"})
            return True
    await sio.save_session(sid, {"user_id": None, "role": "guest"})
    return True


@sio.event
async def disconnect(sid: str):
    logger.debug("Socket disconnected sid=%s", sid)


@sio.event
async def join_listing(sid: str, data: dict):
    listing_id = data.get("listing_id") if isinstance(data, dict) else None
    if listing_id:
        await sio.enter_room(sid, f"listing:{listing_id}")


@sio.event
async def leave_listing(sid: str, data: dict):
    listing_id = data.get("listing_id") if isinstance(data, dict) else None
    if listing_id:
        await sio.leave_room(sid, f"listing:{listing_id}")


async def emit_to_user(user_id: int, event: str, data: Any) -> None:
    await sio.emit(event, data, room=f"user:{user_id}")


async def emit_to_listing(listing_id: int, event: str, data: Any) -> None:
    await sio.emit(event, data, room=f"listing:{listing_id}")


async def emit_ticker(event: str, data: Any) -> None:
    await sio.emit(event, data, room="ticker")


async def emit_to_role(role: str, event: str, data: Any) -> None:
    await sio.emit(event, data, room=f"role:{role}")
