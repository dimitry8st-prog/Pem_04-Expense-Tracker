"""Утилиты загрузки медиафайлов из Telegram в память (BytesIO)."""

import logging
from io import BytesIO

from aiogram import Bot
from aiogram.types import Document, PhotoSize

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


class MediaDownloadError(Exception):
    """Ошибка при скачивании или валидации файла."""


async def download_photo(bot: Bot, photo: PhotoSize) -> tuple[BytesIO, str]:
    """Скачивает фото чека в BytesIO. Возвращает (buffer, mime_type)."""
    if photo.file_size and photo.file_size > MAX_FILE_SIZE:
        raise MediaDownloadError("Фото слишком большое (макс. 20 МБ).")

    buffer = BytesIO()
    await bot.download(photo, destination=buffer)
    buffer.seek(0)

    if buffer.getbuffer().nbytes == 0:
        raise MediaDownloadError("Получен пустой файл фото.")

    logger.debug("Фото скачано: %d байт", buffer.getbuffer().nbytes)
    return buffer, "image/jpeg"


async def download_voice(bot: Bot, file_id: str, file_size: int | None) -> BytesIO:
    """Скачивает голосовое сообщение в BytesIO."""
    if file_size and file_size > MAX_FILE_SIZE:
        raise MediaDownloadError("Голосовое сообщение слишком большое (макс. 20 МБ).")

    buffer = BytesIO()
    await bot.download(file_id, destination=buffer)
    buffer.seek(0)

    if buffer.getbuffer().nbytes == 0:
        raise MediaDownloadError("Получен пустой аудиофайл.")

    logger.debug("Голосовое скачано: %d байт", buffer.getbuffer().nbytes)
    return buffer


async def download_document_image(bot: Bot, document: Document) -> tuple[BytesIO, str]:
    """Скачивает изображение, отправленное как документ."""
    if not document.mime_type or not document.mime_type.startswith("image/"):
        raise MediaDownloadError("Документ не является изображением. Отправьте фото чека.")

    if document.file_size and document.file_size > MAX_FILE_SIZE:
        raise MediaDownloadError("Файл слишком большой (макс. 20 МБ).")

    buffer = BytesIO()
    await bot.download(document, destination=buffer)
    buffer.seek(0)

    if buffer.getbuffer().nbytes == 0:
        raise MediaDownloadError("Получен пустой файл.")

    return buffer, document.mime_type
