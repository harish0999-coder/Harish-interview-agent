from typing import Optional, Any, Dict, List
from pydantic import BaseModel


class InterviewRequest(BaseModel):
    sessionId: str
    # Present only on the very first call for a session
    candidate: Optional[Dict[str, Any]] = None
    # Present on every call after the first
    message: Optional[str] = None


class Feedback(BaseModel):
    summary: str
    strengths: List[str]
    gaps: List[str]
    next: List[str]


class InterviewResponse(BaseModel):
    reply: str
    done: bool
    feedback: Optional[Feedback] = None
