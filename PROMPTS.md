# AI Usage Log

Built with Claude (Anthropic) as the primary AI coding assistant, via chat + agentic file/code tools.

## 1. Problem selection
Prompt: analyze the three hackathon problem statements and recommend which to build, evaluated
against my own stack and the judging/eligibility process.
Outcome: chose **Problem Statement 2 — The Interview Agent**, over the ABTalks redesign (frontend-
only, subjective design judging) and the Autonomous AI Creator (48-hour unattended uptime risk on
serverless hosting). Reasoning: bounded, checklist-verifiable requirements; stateless-per-request
architecture; directly matches prior agentic/RAG project experience (LangGraph agents, structured
LLM output, FastAPI backends).

## 2. Data analysis
Uploaded `curriculum.json`, `candidates.json`, and `technical-spec.md`. Asked Claude to inspect
the real shapes (module/day structure, mission `passed/skipped/attempts` fields, the exact
`POST /api/interview` start/turn/end contract) before writing any code, rather than assuming a
generic schema.

## 3. Architecture decision
Requirement: use Gemini only for the LLM, MongoDB only for storage.
Design produced: FastAPI single-service app (API + a static demo chat UI on the same origin, to
avoid a second deploy target and CORS complexity) · Motor (async MongoDB driver) for session state
· `google-genai` SDK with `response_schema` JSON mode for both the per-turn model output and the
final feedback object, so parsing is never regex/string-fragile.

## 4. Core logic Claude wrote
- `app/curriculum_utils.py` — candidate → prioritized, module-diverse interview plan (skipped →
  failed → struggled → mastered topics), grounded in the actual `signals`/`missions` fields in
  `candidates.json`.
- `app/gemini_agent.py` — system-instruction construction, per-turn generation, final feedback
  generation, all schema-constrained.
- `main.py` — implements the exact start/turn/end contract from `technical-spec.md`, with
  server-side enforcement so the interview can never end before the minimum 8 questions / 4
  distinct days, and always terminates by a hard ceiling.
- `static/index.html` — vanilla JS chat UI for the live demo, no build step.

## 5. Verification
Asked Claude to dry-run the full session lifecycle (start → N turns → feedback) against the real
`candidates.json` data using mocked Gemini/Mongo calls, to confirm the response shapes and
termination logic satisfy the technical spec exactly before wiring up real API keys.

## Human review
All generated code was reviewed, and the focus-plan prioritization logic and termination
guarantees were specifically checked against the technical spec's minimums before accepting.
