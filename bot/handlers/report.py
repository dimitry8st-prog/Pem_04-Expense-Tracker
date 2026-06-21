"""Обработчики сбора медиа, пайплайна AI и подтверждения отчёта."""

import logging
from io import BytesIO

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards import confirmation_keyboard
from bot.models.schemas import ExpenseReportResult
from bot.services.economics import economics
from bot.services.openai_service import OpenAIService, OpenAIServiceError
from bot.services.sheets_service import SheetsService
from bot.states import ReportStates
from bot.utils.media import (
    MediaDownloadError,
    download_document_image,
    download_photo,
    download_voice,
)

router = Router(name="report")
logger = logging.getLogger(__name__)

openai_service = OpenAIService()
sheets_service = SheetsService()


def _format_report_message(report: ExpenseReportResult) -> str:
    """Формирует Markdown-сообщение для пользователя на основе human_message."""
    header = "📋 *Результат анализа авансового отчёта*\n\n"
    confidence_line = f"\n\n🎯 Уверенность: {report.confidence_score:.0%}"
    if report.confidence_score < 0.8:
        confidence_line += "\n⚠️ _Рекомендуем перепроверить данные вручную._"
    return header + report.human_message + confidence_line


async def _try_process_pipeline(message: Message, state: FSMContext, bot: Bot) -> None:
    """
    Запускает полный пайплайн, когда собраны и чек, и голосовое.
    Этапы: Whisper → Vision → Synthesis → отправка результата.
    """
    data = await state.get_data()
    receipt_bytes: bytes | None = data.get("receipt_bytes")
    receipt_mime: str | None = data.get("receipt_mime")
    voice_bytes: bytes | None = data.get("voice_bytes")

    if not receipt_bytes or not voice_bytes:
        return

    await state.set_state(ReportStates.processing)
    status_msg = await message.answer("⏳ Обрабатываю отчёт: Whisper → Vision → Synthesis...")

    try:
        # --- Этап 1: STT (Whisper) ---
        voice_buffer = BytesIO(voice_bytes)
        transcript = await openai_service.transcribe_audio(voice_buffer)

        # --- Этап 2: Vision (GPT-4o + Промпт 1) ---
        image_buffer = BytesIO(receipt_bytes)
        vision_result = await openai_service.analyze_receipt_image(
            image_buffer,
            mime_type=receipt_mime or "image/jpeg",
        )

        # --- Этап 3: Synthesis (GPT-4o-mini + Промпт 2) ---
        report = await openai_service.synthesize_report(vision_result, transcript)

        economics.log_processed(message.from_user.id, report.confidence_score)

        report_dict = report.model_dump()
        await state.update_data(pending_report=report_dict)
        await state.set_state(ReportStates.awaiting_confirmation)

        await status_msg.delete()
        await message.answer(
            _format_report_message(report),
            parse_mode="Markdown",
            reply_markup=confirmation_keyboard(),
        )

    except OpenAIServiceError as exc:
        logger.exception("Ошибка OpenAI при обработке отчёта")
        await status_msg.edit_text(f"❌ {exc}\n\nПопробуйте /new для повторной отправки.")
        await state.clear()
    except Exception as exc:
        logger.exception("Неожиданная ошибка пайплайна")
        await status_msg.edit_text(
            f"❌ Произошла ошибка: {exc}\n\nПопробуйте /new для повторной отправки."
        )
        await state.clear()


async def _ensure_session(message: Message, state: FSMContext) -> bool:
    """Автоматически начинает сессию, если пользователь отправил медиа без /new."""
    current = await state.get_state()
    if current is None:
        await state.set_state(ReportStates.waiting_for_receipt)
        await state.update_data(receipt_bytes=None, receipt_mime=None, voice_bytes=None)
    return True


@router.message(F.photo)
async def handle_photo(message: Message, state: FSMContext, bot: Bot) -> None:
    """Приём фото чека (самое большое разрешение)."""
    await _ensure_session(message, state)
    current = await state.get_state()

    if current == ReportStates.processing:
        await message.answer("⏳ Подождите, идёт обработка предыдущего отчёта.")
        return

    try:
        photo = message.photo[-1]
        buffer, mime = await download_photo(bot, photo)
        await state.update_data(receipt_bytes=buffer.read(), receipt_mime=mime)
        logger.info("Пользователь %s отправил фото чека", message.from_user.id)

        data = await state.get_data()
        if data.get("voice_bytes"):
            await _try_process_pipeline(message, state, bot)
        else:
            await state.set_state(ReportStates.waiting_for_voice)
            await message.answer("📸 Чек получен! Теперь отправьте *голосовое сообщение* с пояснением.", parse_mode="Markdown")

    except MediaDownloadError as exc:
        await message.answer(f"❌ {exc}")


@router.message(F.document)
async def handle_document(message: Message, state: FSMContext, bot: Bot) -> None:
    """Приём изображения, отправленного как документ."""
    if not message.document or not message.document.mime_type:
        return
    if not message.document.mime_type.startswith("image/"):
        return

    await _ensure_session(message, state)
    current = await state.get_state()

    if current == ReportStates.processing:
        await message.answer("⏳ Подождите, идёт обработка предыдущего отчёта.")
        return

    try:
        buffer, mime = await download_document_image(bot, message.document)
        await state.update_data(receipt_bytes=buffer.read(), receipt_mime=mime)
        logger.info("Пользователь %s отправил чек как документ", message.from_user.id)

        data = await state.get_data()
        if data.get("voice_bytes"):
            await _try_process_pipeline(message, state, bot)
        else:
            await state.set_state(ReportStates.waiting_for_voice)
            await message.answer("📸 Чек получен! Теперь отправьте *голосовое сообщение* с пояснением.", parse_mode="Markdown")

    except MediaDownloadError as exc:
        await message.answer(f"❌ {exc}")


@router.message(F.voice)
async def handle_voice(message: Message, state: FSMContext, bot: Bot) -> None:
    """Приём голосового сообщения с пояснением."""
    await _ensure_session(message, state)
    current = await state.get_state()

    if current == ReportStates.processing:
        await message.answer("⏳ Подождите, идёт обработка предыдущего отчёта.")
        return

    try:
        buffer = await download_voice(bot, message.voice.file_id, message.voice.file_size)
        await state.update_data(voice_bytes=buffer.read())
        logger.info("Пользователь %s отправил голосовое", message.from_user.id)

        data = await state.get_data()
        if data.get("receipt_bytes"):
            await _try_process_pipeline(message, state, bot)
        else:
            await state.set_state(ReportStates.waiting_for_receipt)
            await message.answer("🎤 Голосовое получено! Теперь отправьте *фото чека*.", parse_mode="Markdown")

    except MediaDownloadError as exc:
        await message.answer(f"❌ {exc}")


@router.callback_query(F.data == "report:confirm")
async def handle_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    """Подтверждение отчёта: логирование JSON и опционально Google Sheets."""
    data = await state.get_data()
    report_dict = data.get("pending_report")

    if not report_dict:
        await callback.answer("Данные отчёта не найдены. Начните заново: /new", show_alert=True)
        return

    user_id = callback.from_user.id
    economics.log_confirmed(user_id, report_dict)

    if sheets_service.is_available:
        sheets_service.append_report(user_id, report_dict)

    extracted = report_dict.get("extracted_data", {})
    analysis = report_dict.get("analysis", {})
    total = extracted.get("total", "—")
    currency = extracted.get("currency", "")
    category = analysis.get("category", "—")

    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        f"✅ Чек на *{total} {currency}* успешно добавлен в категорию "
        f"«*{category}*».\n\n"
        f"Данные сохранены для интеграции с ERP/1С.",
        parse_mode="Markdown",
    )
    await callback.answer("Отчёт подтверждён!")
    await state.clear()


@router.callback_query(F.data == "report:reject")
async def handle_reject(callback: CallbackQuery, state: FSMContext) -> None:
    """Отклонение / исправление: предложение начать заново."""
    economics.log_rejected(callback.from_user.id)

    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "❌ Отчёт отклонён.\n\n"
        "Отправьте /new и загрузите чек и голосовое заново "
        "или уточните данные в новом голосовом сообщении."
    )
    await callback.answer("Отклонено")
    await state.clear()
