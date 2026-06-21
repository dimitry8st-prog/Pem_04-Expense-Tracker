"""FSM-состояния для сбора чека и голосового сообщения."""

from aiogram.fsm.state import State, StatesGroup


class ReportStates(StatesGroup):
    """Машина состояний авансового отчёта."""

    waiting_for_receipt = State()
    waiting_for_voice = State()
    processing = State()
    awaiting_confirmation = State()
