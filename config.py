"""Central configuration. Everything secret comes from the .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return int(default)


# --- LLM (same provider / model / temperature as the Colab notebook) -------------
# crewai + litellm read GROQ_API_KEY from the environment; load_dotenv() above sets it.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "groq/openai/gpt-oss-120b").strip()
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))

# --- Google Sheets ---------------------------------------------------------------
GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "").strip()
GOOGLE_WORKSHEET_NAME = os.getenv("GOOGLE_WORKSHEET_NAME", "").strip()  # blank = first tab
_cred = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials/service_account.json").strip()
GOOGLE_CREDENTIALS_FILE = str((BASE_DIR / _cred) if not os.path.isabs(_cred) else _cred)

# Optional: Google Places API key (only used for leads that have no website)
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()

# --- Email (SMTP) ----------------------------------------------------------------
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
SMTP_PORT = _int("SMTP_PORT", 587)
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
FROM_EMAIL = os.getenv("FROM_EMAIL", "").strip() or SMTP_USER
FROM_NAME = os.getenv("FROM_NAME", "").strip()
REPLY_TO = os.getenv("REPLY_TO", "").strip()

# Used to fill "[Your Name]" / "[Your Company]" style placeholders the LLM may leave in
SENDER_NAME = os.getenv("SENDER_NAME", "").strip() or FROM_NAME
SENDER_COMPANY = os.getenv("SENDER_COMPANY", "").strip()
SENDER_PHONE = os.getenv("SENDER_PHONE", "")

# --- Agent behaviour -------------------------------------------------------------
DAILY_LIMIT = _int("DAILY_LIMIT", 5)                  # max successful clients per day
DELAY_BETWEEN_LEADS_SECONDS = _int("DELAY_BETWEEN_LEADS_SECONDS", 20)
TIMEZONE = os.getenv("TIMEZONE", "UTC").strip()       # defines when "a day" starts/ends
DRY_RUN = _bool("DRY_RUN", False)                     # True = generate emails but never send
DEMO_MODE = _bool("DEMO_MODE", False)                 # True = fake leads, no external calls

# --- Flask -----------------------------------------------------------------------
HOST = os.getenv("HOST", "127.0.0.1")
PORT = _int("PORT", 5000)


def config_issues():
    """Human-readable list of what is missing for a real (non-demo) run."""
    if DEMO_MODE:
        return []
    issues = []
    if not GROQ_API_KEY:
        issues.append("GROQ_API_KEY is not set in .env")
    if not GOOGLE_SHEET_ID:
        issues.append("GOOGLE_SHEET_ID is not set in .env")
    if not os.path.exists(GOOGLE_CREDENTIALS_FILE):
        issues.append(f"Google service-account file not found: {GOOGLE_CREDENTIALS_FILE}")
    if not DRY_RUN:
        if not SMTP_USER or not SMTP_PASSWORD:
            issues.append("SMTP_USER / SMTP_PASSWORD are not set in .env (or set DRY_RUN=true)")
    return issues
