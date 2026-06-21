"""Pydantic-схемы для структурированного JSON от OpenAI (parse API)."""

from typing import Optional

from pydantic import BaseModel, Field


class ReceiptVisionResult(BaseModel):
    """Результат этапа Vision (Промпт 1): распознавание чека."""

    seller: Optional[str] = Field(default=None, description="Название продавца/магазина")
    total_amount: Optional[float] = Field(default=None, description="Итоговая сумма")
    currency: Optional[str] = Field(default=None, description="Валюта (RUB, USD, EUR)")
    purchase_date: Optional[str] = Field(default=None, description="Дата покупки")
    items: list[str] = Field(default_factory=list, description="Список купленных товаров")
    raw_text: str = Field(description="Сырой OCR-текст с фото чека")


class ExtractedData(BaseModel):
    """Извлечённые данные из чека (финальный JSON)."""

    seller: Optional[str] = None
    total: Optional[float] = None
    currency: Optional[str] = None
    date: Optional[str] = Field(default=None, description="Дата в формате YYYY-MM-DD")
    items: list[str] = Field(default_factory=list)


class Analysis(BaseModel):
    """Классификация и обоснование расхода."""

    category: str
    justification: str = Field(description="Краткое обоснование, макс. 15 слов")


class ExpenseReportResult(BaseModel):
    """Результат этапа Synthesis (Промпт 2): финальный отчёт."""

    extracted_data: ExtractedData
    analysis: Analysis
    human_message: str
    confidence_score: float = Field(ge=0.0, le=1.0)
