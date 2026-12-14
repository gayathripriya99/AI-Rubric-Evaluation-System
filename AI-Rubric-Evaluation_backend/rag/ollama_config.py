import os
from pathlib import Path

from dotenv import load_dotenv


# Locate the backend directory independently of the current working directory.
BACKEND_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from the backend .env file.
ENV_FILE = BACKEND_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE)

# Read the Ollama server address.
OLLAMA_BASE_URL = (
    os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434"
).rstrip("/")

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()

if not OLLAMA_MODEL:
    raise RuntimeError("OLLAMA_MODEL must not be empty.")
# Select the AI provider: ollama for local development, groq for production.
AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama").strip().lower()
if AI_PROVIDER not in {"ollama", "groq"}:
    raise RuntimeError("AI_PROVIDER must be either 'ollama' or 'groq'.")

# Used only when AI_PROVIDER=groq.
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
if not GROQ_MODEL:
    raise RuntimeError("GROQ_MODEL must not be empty.")