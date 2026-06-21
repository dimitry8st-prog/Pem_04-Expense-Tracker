"""Обработчики команд /start, /help, /stats, /cancel."""

import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.services.economics import economics
from bot.states import ReportStates

router = Router(name="common")
logger = logging.getLogger(__name__)

WELCOME_TEXT = (
    "👋 Привет! Я бот для обработки *авансовых отчётов*.\n\n"
    "Отправьте *фото чека* и *голосовое сообщение* с пояснением "
    "(можно в любом порядке, в рамках одной сессии).\n\n"
    "Команды:\n"
    "/new — начать новый отчёт\n"
    "/cancel — отменить текущую сессию\n"
    "/stats — статистика обработки\n"
    "/help — справка"
)

HELP_TEXT = (
    "📋 *Как пользоваться ботом:*\n\n"
    "1. Нажмите /new или просто отправьте фото чека\n"
    "2. Запишите голосовое с пояснением (например: «Обед с клиентами»)\n"
    "3. Дождитесь анализа и проверьте результат\n"
    "4. Нажмите ✅ Подтвердить или ❌ Исправить\n\n"
    "Бот распознаёт чек (GPT-4o Vision), транскрибирует голос (Whisper) "
    "и категоризирует расход (GPT-4o-mini)."
)


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(WELCOME_TEXT, parse_mode="Markdown")


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, parse_mode="Markdown")


@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    await message.answer(economics.summary())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    if current is None:
        await message.answer("Нет активной сессии. Отправьте /new для начала.")
        return
    await state.clear()
    await message.answer("❌ Сессия отменена. Отправьте /new для нового отчёта.")


@router.message(Command("new"))
async def cmd_new(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(ReportStates.waiting_for_receipt)
    await state.update_data(receipt_bytes=None, receipt_mime=None, voice_bytes=None)
    await message.answer(
        "📎 Начинаем новый отчёт.\n"
        "Отправьте *фото чека* и *голосовое сообщение* (в любом порядке).",
        parse_mode="Markdown",
    )
