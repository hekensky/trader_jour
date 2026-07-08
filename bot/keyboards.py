from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

MAIN_MENU = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="➕ Новая сделка")],
        [KeyboardButton(text="⏳ Ожидают TVH"), KeyboardButton(text="📈 Активные")],
        [KeyboardButton(text="📜 История"), KeyboardButton(text="📊 Статистика")],
    ],
    resize_keyboard=True,
)

CANCEL_KB = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="❌ Отмена")]],
    resize_keyboard=True,
)


def trade_actions_kb(trade_id: int, status: str) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []

    if status == "waiting_entry":
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✅ Вошёл по TVH",
                    callback_data=f"activate:{trade_id}",
                ),
                InlineKeyboardButton(
                    text="🚫 Не дошло до TVH",
                    callback_data=f"cancel:{trade_id}",
                ),
            ]
        )
    elif status == "active":
        buttons.append(
            [
                InlineKeyboardButton(
                    text="🎯 Закрыто по тейку",
                    callback_data=f"close_tp:{trade_id}",
                ),
                InlineKeyboardButton(
                    text="🛑 Закрыто по стопу",
                    callback_data=f"close_sl:{trade_id}",
                ),
            ]
        )

    buttons.append(
        [InlineKeyboardButton(text="📋 Подробнее", callback_data=f"detail:{trade_id}")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def history_item_kb(trade_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📋 Подробнее", callback_data=f"detail:{trade_id}")]
        ]
    )


def back_to_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="« Назад", callback_data="back_menu")]]
    )
