from datetime import datetime, timezone
from typing import Any, Dict, Optional

from motor.motor_asyncio import AsyncIOMotorClient

from app.config import MONGODB_URI, MONGODB_DB

_client: Optional[AsyncIOMotorClient] = None


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGODB_URI)
    return _client


def get_db():
    return get_client()[MONGODB_DB]


def sessions_collection():
    return get_db()["interview_sessions"]


async def create_session(session_id: str, candidate: Dict[str, Any], focus_plan: Dict[str, Any]) -> Dict[str, Any]:
    doc = {
        "sessionId": session_id,
        "candidate": candidate,
        "focusPlan": focus_plan,
        "history": [],          # [{role: "interviewer"|"candidate", content: str}]
        "daysCovered": [],      # list[int] curriculum days actually asked about
        "questionsAsked": 0,
        "status": "active",     # active | completed
        "feedback": None,
        "createdAt": datetime.now(timezone.utc),
        "updatedAt": datetime.now(timezone.utc),
    }
    await sessions_collection().insert_one(doc)
    return doc


async def get_session(session_id: str) -> Optional[Dict[str, Any]]:
    return await sessions_collection().find_one({"sessionId": session_id})


async def update_session(session_id: str, update: Dict[str, Any]) -> None:
    update["updatedAt"] = datetime.now(timezone.utc)
    await sessions_collection().update_one({"sessionId": session_id}, {"$set": update})


async def push_history(session_id: str, role: str, content: str) -> None:
    await sessions_collection().update_one(
        {"sessionId": session_id},
        {"$push": {"history": {"role": role, "content": content}},
         "$set": {"updatedAt": datetime.now(timezone.utc)}},
    )
