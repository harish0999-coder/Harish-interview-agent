import json
import logging

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app import db, gemini_agent
from app.config import MIN_QUESTIONS, MIN_DAYS_COVERED, MAX_QUESTIONS
from app.curriculum_utils import build_focus_plan, day_lookup
from app.models import InterviewRequest, InterviewResponse, Feedback

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("interview-agent")

app = FastAPI(title="AI Cohort Interview Agent")


@app.get("/health")
async def health():
    return {"status": "ok"}


# --- demo candidates for the UI dropdown (NOT part of the required contract) ---
@app.get("/api/demo-candidates")
async def demo_candidates():
    with open("data/sample_candidates.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return [
        {"id": c["member"]["id"], "name": c["member"]["name"], "role": c["member"]["jobRole"]}
        for c in data["candidates"]
    ]


@app.get("/api/demo-candidates/{candidate_id}")
async def demo_candidate(candidate_id: str):
    with open("data/sample_candidates.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    for c in data["candidates"]:
        if c["member"]["id"] == candidate_id:
            return c
    raise HTTPException(status_code=404, detail="candidate not found")


# --- the single required endpoint ---
@app.post("/api/interview", response_model=InterviewResponse)
async def interview(req: InterviewRequest):
    existing = await db.get_session(req.sessionId)

    # ---------- 1. START ----------
    if existing is None:
        if not req.candidate:
            raise HTTPException(status_code=400, detail="candidate is required to start a new session")

        focus_plan = build_focus_plan(req.candidate)
        await db.create_session(req.sessionId, req.candidate, focus_plan)

        try:
            turn = gemini_agent.start_interview(focus_plan)
        except Exception as e:
            logger.exception("Gemini start_interview failed")
            raise HTTPException(status_code=502, detail=f"model error: {e}")

        await db.push_history(req.sessionId, "interviewer", turn["reply"])
        await db.update_session(req.sessionId, {
            "daysCovered": [turn["topic_day"]] if turn.get("topic_day") else [],
            "questionsAsked": 1,
        })
        return InterviewResponse(reply=turn["reply"], done=False)

    # ---------- session already completed ----------
    if existing["status"] == "completed":
        return InterviewResponse(
            reply="Interview completed.",
            done=True,
            feedback=Feedback(**existing["feedback"]),
        )

    # ---------- 2 / 3. CONTINUE or END ----------
    if req.message is None:
        raise HTTPException(status_code=400, detail="message is required to continue an existing session")

    await db.push_history(req.sessionId, "candidate", req.message)

    session = await db.get_session(req.sessionId)
    focus_plan = session["focusPlan"]
    history = session["history"]
    days_covered = session["daysCovered"]
    questions_asked = session["questionsAsked"]

    try:
        turn = gemini_agent.next_turn(focus_plan, history, days_covered, questions_asked)
    except Exception as e:
        logger.exception("Gemini next_turn failed")
        raise HTTPException(status_code=502, detail=f"model error: {e}")

    new_days_covered = days_covered + ([turn["topic_day"]] if turn.get("topic_day") else [])
    new_questions_asked = questions_asked + 1

    # Hard server-side guarantee: the model's own judgment can never end the
    # interview before the contractual minimums are met, and it is always
    # forced to end once the ceiling is hit (so the API can never hang forever).
    meets_minimums = new_questions_asked >= MIN_QUESTIONS and len(set(new_days_covered)) >= MIN_DAYS_COVERED
    must_stop = new_questions_asked >= MAX_QUESTIONS
    should_conclude = must_stop or (meets_minimums and turn.get("ready_to_conclude"))

    await db.push_history(req.sessionId, "interviewer", turn["reply"])
    await db.update_session(req.sessionId, {
        "daysCovered": new_days_covered,
        "questionsAsked": new_questions_asked,
    })

    if not should_conclude:
        return InterviewResponse(reply=turn["reply"], done=False)

    # ---------- generate final structured feedback ----------
    session = await db.get_session(req.sessionId)
    try:
        feedback = gemini_agent.generate_feedback(focus_plan, session["history"], session["daysCovered"])
    except Exception as e:
        logger.exception("Gemini generate_feedback failed")
        raise HTTPException(status_code=502, detail=f"model error: {e}")

    await db.update_session(req.sessionId, {"status": "completed", "feedback": feedback})

    return InterviewResponse(reply="Interview completed.", done=True, feedback=Feedback(**feedback))


# --- serve the demo chat UI at "/" ---
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def index():
    return FileResponse("static/index.html")
