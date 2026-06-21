"""Конфигурация бота: загрузка переменных окружения."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Telegram
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

# OpenAI
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_TIMEOUT: float = float(os.getenv("OPENAI_TIMEOUT", "60"))

# Модели
WHISPER_MODEL: str = os.getenv("WHISPER_MODEL", "whisper-1")
VISION_MODEL: str = os.getenv("VISION_MODEL", "gpt-4o")
SYNTHESIS_MODEL: str = os.getenv("SYNTHESIS_MODEL", "gpt-4o-mini")

# Google Sheets (опционально)
GOOGLE_SHEETS_ENABLED: bool = os.getenv("GOOGLE_SHEETS_ENABLED", "false").lower() == "true"
GOOGLE_SHEETS_CREDENTIALS: str = os.getenv(
    "GOOGLE_SHEETS_CREDENTIALS",
    str(Path(__file__).parent.parent / "credentials.json"),
)
GOOGLE_SHEET_ID: str = os.getenv("GOOGLE_SHEET_ID", "")

# Логирование
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
