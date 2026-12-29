from pathlib import Path
import os
from dotenv import load_dotenv, set_key

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "backend" / "data"
RUNTIME_DIR = BASE_DIR / "data"
SAMPLE_DIR = BASE_DIR / "sample_assets"
FRONTEND_DIR = BASE_DIR / "frontend"
ENV_PATH = BASE_DIR / ".env"

RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
SAMPLE_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(ENV_PATH)

SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
HOST = os.getenv("HOST", "127.0.0.1").strip()
PORT = int(os.getenv("PORT", "8000"))

DB_PATH = RUNTIME_DIR / "grahak_raksha.db"


def get_sarvam_key() -> str:
    val = os.getenv("SARVAM_API_KEY", SARVAM_API_KEY).strip()
    if not val and ENV_PATH.exists():
        load_dotenv(ENV_PATH, override=True)
        val = os.getenv("SARVAM_API_KEY", "").strip()
    return val


def get_gemini_key() -> str:
    val = os.getenv("GEMINI_API_KEY", GEMINI_API_KEY).strip()
    if not val and ENV_PATH.exists():
        load_dotenv(ENV_PATH, override=True)
        val = os.getenv("GEMINI_API_KEY", "").strip()
    return val


def get_gemini_model() -> str:
    return os.getenv("GEMINI_MODEL", GEMINI_MODEL).strip() or "gemini-2.0-flash"


def save_api_keys(
    sarvam_key: str | None = None,
    gemini_key: str | None = None,
    gemini_model: str | None = None,
) -> dict:
    """Persist API keys to local .env and refresh process environment."""
    global SARVAM_API_KEY, GEMINI_API_KEY, GEMINI_MODEL
    if not ENV_PATH.exists():
        ENV_PATH.write_text("", encoding="utf-8")

    if sarvam_key is not None:
        cleaned = sarvam_key.strip()
        os.environ["SARVAM_API_KEY"] = cleaned
        SARVAM_API_KEY = cleaned
        set_key(str(ENV_PATH), "SARVAM_API_KEY", cleaned, quote_mode="never")

    if gemini_key is not None:
        cleaned = gemini_key.strip()
        os.environ["GEMINI_API_KEY"] = cleaned
        GEMINI_API_KEY = cleaned
        set_key(str(ENV_PATH), "GEMINI_API_KEY", cleaned, quote_mode="never")

    if gemini_model is not None and gemini_model.strip():
        cleaned = gemini_model.strip()
        os.environ["GEMINI_MODEL"] = cleaned
        GEMINI_MODEL = cleaned
        set_key(str(ENV_PATH), "GEMINI_MODEL", cleaned, quote_mode="never")

    return {
        "sarvam_configured": bool(get_sarvam_key()),
        "gemini_vision_configured": bool(get_gemini_key()),
        "gemini_model": get_gemini_model(),
    }
