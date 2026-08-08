import os
from dotenv import load_dotenv

load_dotenv()

# --- Gemini ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# --- MongoDB ---
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB = os.getenv("MONGODB_DB", "interview_agent")

# --- Interview rules (hard requirements from the technical spec) ---
MIN_QUESTIONS = int(os.getenv("MIN_QUESTIONS", 8))
MIN_DAYS_COVERED = int(os.getenv("MIN_DAYS_COVERED", 4))
MAX_QUESTIONS = int(os.getenv("MAX_QUESTIONS", 12))  # safety ceiling so the interview always terminates

CURRICULUM_PATH = os.getenv("CURRICULUM_PATH", "data/curriculum.json")
