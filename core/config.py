"""Settings. Everything lives in .env; update() rewrites it and refreshes values live."""
import os, re, json
from pathlib import Path
try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
DATA_DIR = BASE_DIR / "data"
PHOTOS_DIR, SHOTS_DIR, FACES_DIR = DATA_DIR / "photos", DATA_DIR / "screenshots", DATA_DIR / "faces"
LOG_DIR, TMP_DIR = DATA_DIR / "logs", DATA_DIR / "tmp"
for _d in (DATA_DIR, PHOTOS_DIR, SHOTS_DIR, FACES_DIR, LOG_DIR, TMP_DIR):
    _d.mkdir(parents=True, exist_ok=True)

LANGUAGES = {"english": "en-IN", "hindi": "hi-IN", "marathi": "mr-IN", "gujarati": "gu-IN",
             "tamil": "ta-IN", "bengali": "bn-IN", "spanish": "es-ES", "french": "fr-FR",
             "german": "de-DE", "japanese": "ja-JP"}
THEME_NAMES = ["classic", "ironman", "matrix", "violet"]


def _b(name, default="false"):
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


def _load():
    if load_dotenv and ENV_PATH.exists():
        load_dotenv(ENV_PATH, override=True)
    e, g = os.getenv, globals()
    g.update(
        USER_NAME=e("JARVIS_USER", "Sir"), LANGUAGE=e("JARVIS_LANGUAGE", "en-IN"), CITY=e("JARVIS_CITY", "Mumbai"),
        COUNTRY_CODE=e("DEFAULT_COUNTRY_CODE", "+91"), WAKE_WORD=e("WAKE_WORD", "jarvis").strip().lower() or "jarvis",
        HOTKEY=e("HOTKEY", "ctrl+space"), THEME=e("THEME", "classic"),
        STT_ENGINE=e("STT_ENGINE", "google").lower(), WHISPER_MODEL=e("WHISPER_MODEL", "base"),
        TTS_ENGINE=e("TTS_ENGINE", "edge").lower(), FACE_LOGIN=_b("FACE_LOGIN"), PIN=e("JARVIS_PIN", ""),
        BRIEFING_ON_START=_b("BRIEFING_ON_START"),
        GEMINI_API_KEY=e("GEMINI_API_KEY", ""), GEMINI_MODEL=e("GEMINI_MODEL", "gemini-2.0-flash"),
        GROQ_API_KEY=e("GROQ_API_KEY", ""), GROQ_MODEL=e("GROQ_MODEL", "llama-3.3-70b-versatile"),
        OPENAI_API_KEY=e("OPENAI_API_KEY", ""), OPENAI_MODEL=e("OPENAI_MODEL", "gpt-4o-mini"),
        OLLAMA_MODEL=e("OLLAMA_MODEL", ""), OLLAMA_URL=e("OLLAMA_URL", "http://localhost:11434"),
        RAPIDAPI_KEY=e("RAPIDAPI_KEY", ""), RAPIDAPI_NEWS_HOST=e("RAPIDAPI_NEWS_HOST", "real-time-news-data.p.rapidapi.com"),
        EMAIL_ADDRESS=e("EMAIL_ADDRESS", ""), EMAIL_PASSWORD=e("EMAIL_PASSWORD", ""),
        SMTP_SERVER=e("SMTP_SERVER", "smtp.gmail.com"), SMTP_PORT=int(e("SMTP_PORT", "587") or 587),
        IMAP_SERVER=e("IMAP_SERVER", "imap.gmail.com"), CALENDAR_ICS_URL=e("CALENDAR_ICS_URL", ""),
        HA_URL=e("HOME_ASSISTANT_URL", "").rstrip("/"), HA_TOKEN=e("HOME_ASSISTANT_TOKEN", ""),
    )
    g["WAKE_WORDS"] = wake_words()


def wake_words():
    w = globals().get("WAKE_WORD", "jarvis")
    if w == "jarvis":
        return ("jarvis", "jervis", "jarves", "jarvas", "jaarvis", "jarvish", "jar vis", "jarbis")
    return (w,)


def update(values: dict):
    """Persist {ENV_KEY: value} to .env and reload live."""
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    for k, v in values.items():
        v = str(v)
        os.environ[k] = v
        pat = re.compile(rf"^\s*{re.escape(k)}\s*=")
        for i, ln in enumerate(lines):
            if pat.match(ln):
                lines[i] = f"{k}={v}"; break
        else:
            lines.append(f"{k}={v}")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _load()


def load_json(name, default):
    try:
        return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(name, data):
    (DATA_DIR / name).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


_load()
