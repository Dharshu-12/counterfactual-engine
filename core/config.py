"""Central settings. Every other module imports paths and constants from here."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "engine.db"

load_dotenv(BASE_DIR / ".env")  # silently does nothing if .env does not exist

APP_NAME = "Counterfactual Intelligence Engine"
APP_TAGLINE = "Discover the hidden causes of business failure and test the way back."

# Midnight Intelligence palette
COLORS = {
    "bg": "#0B1220",
    "card": "#161C2A",
    "border": "#252E42",
    "teal": "#2DD4BF",
    "gold": "#E0B04C",
    "text": "#E6EAF2",
    "muted": "#8A94A6",
}


def get_gemini_key() -> str | None:
    """Return the Gemini key from the environment (.env), or None. Never print it."""
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return key or None
