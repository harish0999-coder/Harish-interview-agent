# AI Cohort — Interview Agent

An AI agent that conducts a realistic, personalized, multi-turn technical interview based on a
candidate's actual progress through the 31-day AI Cohort curriculum — then produces structured,
evidence-based feedback.

**Stack:** FastAPI (Python) · Gemini (`google-genai`) · MongoDB (Motor, async)

Live demo: `<add your deployed URL here>`
Endpoint: `POST /api/interview`

---

## Why this design

The interesting part of this problem isn't "call an LLM in a loop" — it's **deciding what to
ask and why**, and **guaranteeing** the interview actually satisfies the contract every time,
regardless of what the model decides mid-conversation.

### 1. Editorial judgment: the focus plan (`app/curriculum_utils.py`)
Before any LLM call happens, the candidate's raw signals (`missions[].passed/skipped/attempts`)
are turned into an **ordered interview plan**:

1. **Skipped topics** — probed first, to check whether the gap is conceptual or just time pressure
2. **Failed topics** — checked for remediation since the failed attempt
3. **Struggled topics** (passed, but ≥4 attempts) — probed for real depth vs. brute-forced passing
4. **Mastered topics** (passed first try) — pushed harder, with design-trade-off questions instead of recall

Days are also spread across curriculum **modules** so the interview isn't 8 questions about one
narrow week. This plan is injected into Gemini's system instruction and is the backbone of every
question the agent asks — it's why two candidates with the same score get genuinely different
interviews.

### 2. Structured, schema-constrained generation (`app/gemini_agent.py`)
Every Gemini call uses `response_schema` (JSON mode), so the model always returns a parseable
`{reply, topic_day, ready_to_conclude}` object mid-interview, and a strict
`{summary, strengths, gaps, next}` object for final feedback — matching the spec's feedback
table exactly, with no prompt-fragile string parsing.

### 3. Server-side contract enforcement (`main.py`)
The model is *advisory*, not authoritative, on when to stop. The server tracks
`questionsAsked` and the **distinct** set of `daysCovered` in Mongo, and:

- **never** allows `done: true` before ≥8 questions AND ≥4 distinct days are covered
  (`MIN_QUESTIONS`, `MIN_DAYS_COVERED` in `app/config.py`), even if the model wants to wrap up early
- **always** forces conclusion at a hard ceiling (`MAX_QUESTIONS`, default 12), so the API can
  never hang in an infinite interview

This means the minimum requirements in the brief are met deterministically — not "usually met by
a well-behaved prompt."

### 4. Session state lives in MongoDB, not in the process
`sessionId` → one document holding `candidate`, `focusPlan`, `history`, `daysCovered`,
`questionsAsked`, `status`, `feedback`. The API is fully stateless between requests (any
instance/replica can serve any turn), which is what "maintain interview state using the provided
`sessionId`" actually requires in a real deployment.

---

## API contract (unchanged from the spec)

```
POST /api/interview
```

**Start:** `{ "sessionId": "...", "candidate": { ...candidate.json } }` → `{ "reply": "...", "done": false }`
**Turn:** `{ "sessionId": "...", "message": "..." }` → `{ "reply": "...", "done": false }`
**End:** → `{ "reply": "Interview completed.", "done": true, "feedback": { "summary", "strengths", "gaps", "next" } }`

No authentication, matching the spec.

### Non-contract convenience endpoints (for the demo UI only)
- `GET /api/demo-candidates` — list of sample candidates for the dropdown
- `GET /api/demo-candidates/{id}` — one candidate's full profile
- `GET /health` — liveness check

These are additive and don't change or replace the required `/api/interview` contract.

---

## Run locally

```bash
cp .env.example .env
# fill in GEMINI_API_KEY and MONGODB_URI (Atlas free tier works fine)

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Open `http://localhost:8000` for the demo chat UI, or call the API directly:

```bash
curl -X POST http://localhost:8000/api/interview \
  -H "Content-Type: application/json" \
  -d '{"sessionId":"demo-1","candidate": <paste one object from data/sample_candidates.json>}'
```

## Deploy

Single service, no build step beyond `pip install` — deploys cleanly to **Render** or **Railway**:

- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Env vars: `GEMINI_API_KEY`, `MONGODB_URI` (MongoDB Atlas), `MONGODB_DB`
- The demo UI is served from the same service at `/`, so one URL is both the live demo and the API.

---

## Requirement checklist

| Requirement | Where |
|---|---|
| Conversational multi-turn interview | `main.py` start/continue flow, session in Mongo |
| ≥8 questions across ≥4 distinct curriculum days | Enforced server-side, `MIN_QUESTIONS` / `MIN_DAYS_COVERED` |
| Follow-up questions from previous answers | `gemini_agent.next_turn` — full transcript in every call, explicit follow-up instruction in system prompt |
| Context maintained throughout | Full history persisted per `sessionId` in MongoDB |
| Structured feedback at the end | `gemini_agent.generate_feedback`, schema-enforced, matches spec's `summary/strengths/gaps/next` table |
| Required HTTP endpoint | `POST /api/interview` in `main.py`, exact request/response shapes from the technical spec |
| Personalization from candidate profile | `curriculum_utils.build_focus_plan` — the core "editorial judgment" layer |

## Out of scope (per brief)
Voice interaction, authentication, persistent user accounts beyond the interview session,
long-term cross-session history, mobile app.
