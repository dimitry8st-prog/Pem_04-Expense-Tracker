"""Сервис OpenAI: Whisper, Vision (GPT-4o), Synthesis (GPT-4o-mini)."""

import base64
import logging
from io import BytesIO
from typing import Optional

from openai import APITimeoutError, AsyncOpenAI, OpenAIError

from bot.config import (
    OPENAI_API_KEY,
    OPENAI_TIMEOUT,
    SYNTHESIS_MODEL,
    VISION_MODEL,
    WHISPER_MODEL,
)
from bot.models.schemas import ExpenseReportResult, ReceiptVisionResult
from bot.prompts import SYNTHESIS_SYSTEM_PROMPT, VISION_SYSTEM_PROMPT, VISION_USER_PROMPT

logger = logging.getLogger(__name__)


class OpenAIServiceError(Exception):
    """Ошибка при обращении к OpenAI API."""


class OpenAIService:
    """Асинхронный клиент для мультимодального пайплайна."""

    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=OPENAI_API_KEY, timeout=OPENAI_TIMEOUT)

    async def transcribe_audio(self, audio_bytes: BytesIO, filename: str = "voice.ogg") -> str:
        """
        Этап STT: отправка аудио в Whisper (whisper-1) для транскрипции.
        """
        audio_bytes.seek(0)
        try:
            logger.info("Whisper: начало транскрипции (%s, %d байт)", filename, audio_bytes.getbuffer().nbytes)
            response = await self._client.audio.transcriptions.create(
                model=WHISPER_MODEL,
                file=(filename, audio_bytes.read(), "audio/ogg"),
                language="ru",
            )
            transcript = response.text.strip()
            logger.info("Whisper: транскрипция получена (%d символов)", len(transcript))
            return transcript
        except APITimeoutError as exc:
            raise OpenAIServiceError("Таймаут при транскрипции аудио. Попробуйте позже.") from exc
        except OpenAIError as exc:
            raise OpenAIServiceError(f"Ошибка Whisper API: {exc}") from exc

    async def analyze_receipt_image(
        self,
        image_bytes: BytesIO,
        mime_type: str = "image/jpeg",
    ) -> ReceiptVisionResult:
        """
        Этап Vision: отправка фото чека в GPT-4o с Промптом 1.
        Используется parse API для гарантированного структурированного JSON.
        """
        image_bytes.seek(0)
        encoded = base64.b64encode(image_bytes.read()).decode("utf-8")
        data_url = f"data:{mime_type};base64,{encoded}"

        try:
            logger.info("Vision: анализ фото чека (модель %s)", VISION_MODEL)
            response = await self._client.beta.chat.completions.parse(
                model=VISION_MODEL,
                messages=[
                    {"role": "system", "content": VISION_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": VISION_USER_PROMPT},
                            {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
                        ],
                    },
                ],
                response_format=ReceiptVisionResult,
            )
            parsed: Optional[ReceiptVisionResult] = response.choices[0].message.parsed
            if parsed is None:
                raise OpenAIServiceError("Vision-модель не вернула структурированный ответ.")
            logger.info("Vision: чек распознан — продавец=%s, сумма=%s", parsed.seller, parsed.total_amount)
            return parsed
        except APITimeoutError as exc:
            raise OpenAIServiceError("Таймаут при распознавании чека. Попробуйте позже.") from exc
        except OpenAIError as exc:
            raise OpenAIServiceError(f"Ошибка Vision API: {exc}") from exc

    async def synthesize_report(
        self,
        vision_result: ReceiptVisionResult,
        voice_transcript: str,
    ) -> ExpenseReportResult:
        """
        Этап Synthesis: объединение OCR-текста и транскрипции голоса в GPT-4o-mini (Промпт 2).
        Цепной промпт выполняет Extraction → Classification → Output Generation.
        """
        raw_text = vision_result.raw_text or self._vision_to_text(vision_result)
        user_content = (
            f"RAW_TEXT_FROM_IMAGE:\n{raw_text}\n\n"
            f"VOICE_TRANSCRIPT:\n{voice_transcript}"
        )

        try:
            logger.info("Synthesis: категоризация и формирование отчёта (модель %s)", SYNTHESIS_MODEL)
            response = await self._client.beta.chat.completions.parse(
                model=SYNTHESIS_MODEL,
                messages=[
                    {"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                response_format=ExpenseReportResult,
            )
            parsed: Optional[ExpenseReportResult] = response.choices[0].message.parsed
            if parsed is None:
                raise OpenAIServiceError("Synthesis-модель не вернула структурированный ответ.")
            logger.info(
                "Synthesis: категория=%s, confidence=%.2f",
                parsed.analysis.category,
                parsed.confidence_score,
            )
            return parsed
        except APITimeoutError as exc:
            raise OpenAIServiceError("Таймаут при анализе данных. Попробуйте позже.") from exc
        except OpenAIError as exc:
            raise OpenAIServiceError(f"Ошибка Synthesis API: {exc}") from exc

    @staticmethod
    def _vision_to_text(vision: ReceiptVisionResult) -> str:
        """Фолбэк: сериализация данных Vision в текст, если raw_text пуст."""
        items = ", ".join(vision.items) if vision.items else "Не распознано"
        return (
            f"Продавец: {vision.seller or 'Не распознано'}\n"
            f"Сумма: {vision.total_amount or 'Не распознано'}\n"
            f"Валюта: {vision.currency or 'Не распознано'}\n"
            f"Дата: {vision.purchase_date or 'Не распознано'}\n"
            f"Товары: {items}"
        )
