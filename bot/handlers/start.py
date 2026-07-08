from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from bot.keyboards import MAIN_MENU

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "👋 <b>Журнал трейдера</b>\n\n"
        "Фиксируй идеи, следи за позициями и анализируй результаты.\n\n"
        "<b>Как это работает:</b>\n"
        "1️⃣ Создай сделку — тикер, TVH, стоп, тейк и причину входа\n"
        "2️⃣ Пока цена не дошла до TVH — сделка в «Ожидают TVH»\n"
        "3️⃣ После входа — переведи в активную и следи\n"
        "4️⃣ Закрой по тейку или стопу с PnL-скрином\n\n"
        "Выбери действие в меню 👇",
        reply_markup=MAIN_MENU,
    )
