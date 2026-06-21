"""Inline-клавиатуры для подтверждения отчёта."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def confirmation_keyboard() -> InlineKeyboardMarkup:
    """Кнопки подтверждения / отклонения результата."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить", callback_data="report:confirm"),
                InlineKeyboardButton(text="❌ Исправить", callback_data="report:reject"),
            ]
        ]
    )
