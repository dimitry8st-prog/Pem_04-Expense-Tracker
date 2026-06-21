"""Опциональная интеграция с Google Sheets через gspread."""

import json
import logging
from datetime import datetime, timezone
from typing import Any

from bot.config import GOOGLE_SHEET_ID, GOOGLE_SHEETS_CREDENTIALS, GOOGLE_SHEETS_ENABLED

logger = logging.getLogger(__name__)


class SheetsService:
    """Запись подтверждённых отчётов в Google Таблицу."""

    HEADERS = [
        "timestamp",
        "user_id",
        "seller",
        "total",
        "currency",
        "date",
        "category",
        "justification",
        "confidence",
        "items",
        "full_json",
    ]

    def __init__(self) -> None:
        self._worksheet = None
        if GOOGLE_SHEETS_ENABLED:
            self._init_client()

    def _init_client(self) -> None:
        try:
            import gspread
            from google.oauth2.service_account import Credentials

            scopes = [
                "https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive",
            ]
            creds = Credentials.from_service_account_file(GOOGLE_SHEETS_CREDENTIALS, scopes=scopes)
            client = gspread.authorize(creds)
            spreadsheet = client.open_by_key(GOOGLE_SHEET_ID)
            self._worksheet = spreadsheet.sheet1

            existing = self._worksheet.row_values(1)
            if existing != self.HEADERS:
                self._worksheet.insert_row(self.HEADERS, 1)

            logger.info("Google Sheets: подключение установлено (sheet=%s)", GOOGLE_SHEET_ID)
        except Exception as exc:
            logger.error("Google Sheets: не удалось подключиться — %s", exc)
            self._worksheet = None

    @property
    def is_available(self) -> bool:
        return self._worksheet is not None

    def append_report(self, user_id: int, report_data: dict[str, Any]) -> None:
        """Добавляет строку с финальным JSON в таблицу."""
        if not self._worksheet:
            logger.warning("Google Sheets: запись пропущена — клиент недоступен")
            return

        extracted = report_data.get("extracted_data", {})
        analysis = report_data.get("analysis", {})
        row = [
            datetime.now(timezone.utc).isoformat(),
            str(user_id),
            extracted.get("seller", ""),
            extracted.get("total", ""),
            extracted.get("currency", ""),
            extracted.get("date", ""),
            analysis.get("category", ""),
            analysis.get("justification", ""),
            report_data.get("confidence_score", ""),
            ", ".join(extracted.get("items", [])),
            json.dumps(report_data, ensure_ascii=False),
        ]
        self._worksheet.append_row(row, value_input_option="USER_ENTERED")
        logger.info("Google Sheets: отчёт пользователя %s сохранён", user_id)
