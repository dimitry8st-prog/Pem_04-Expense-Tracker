"""Логирование экономического эффекта: подсчёт обработанных чеков."""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

# Оценка стоимости обработки одного чека (из ТЗ): ~$0.02
COST_PER_RECEIPT_USD = 0.02
# Экономия vs ручная обработка (4 мин × 500 чеков/мес ≈ 33 ч)
MANUAL_MINUTES_PER_RECEIPT = 4


@dataclass
class EconomicsTracker:
    """Счётчик обработанных и подтверждённых авансовых отчётов."""

    total_processed: int = 0
    total_confirmed: int = 0
    total_rejected: int = 0
    session_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def log_processed(self, user_id: int, confidence: float) -> None:
        self.total_processed += 1
        logger.info(
            "📊 Экономика: обработан чек #%d (user=%s, confidence=%.2f). "
            "API-расход ≈ $%.2f",
            self.total_processed,
            user_id,
            confidence,
            self.total_processed * COST_PER_RECEIPT_USD,
        )

    def log_confirmed(self, user_id: int, report: dict[str, Any]) -> None:
        self.total_confirmed += 1
        saved_minutes = self.total_confirmed * MANUAL_MINUTES_PER_RECEIPT
        logger.info(
            "✅ Экономика: подтверждён отчёт #%d (user=%s). "
            "Сэкономлено ~%d мин ручной работы. Финальный JSON:\n%s",
            self.total_confirmed,
            user_id,
            saved_minutes,
            json.dumps(report, ensure_ascii=False, indent=2),
        )

    def log_rejected(self, user_id: int) -> None:
        self.total_rejected += 1
        logger.info(
            "❌ Экономика: отклонён отчёт (user=%s). Отклонено всего: %d",
            user_id,
            self.total_rejected,
        )

    def summary(self) -> str:
        api_cost = self.total_processed * COST_PER_RECEIPT_USD
        saved_hours = (self.total_confirmed * MANUAL_MINUTES_PER_RECEIPT) / 60
        return (
            f"📈 Статистика сессии бота:\n"
            f"• Обработано чеков: {self.total_processed}\n"
            f"• Подтверждено: {self.total_confirmed}\n"
            f"• Отклонено: {self.total_rejected}\n"
            f"• Расход API: ~${api_cost:.2f}\n"
            f"• Сэкономлено времени: ~{saved_hours:.1f} ч"
        )


economics = EconomicsTracker()
