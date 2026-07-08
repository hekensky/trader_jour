from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from bot import database as db
from bot.keyboards import MAIN_MENU, history_item_kb, trade_actions_kb
from bot.utils import format_stats, format_trade_card

router = Router()


@router.message(F.text == "⏳ Ожидают TVH")
async def list_waiting(message: Message) -> None:
    trades = await db.get_trades_by_status(message.from_user.id, ["waiting_entry"])
    if not trades:
        await message.answer(
            "⏳ Нет сделок, ожидающих TVH.\n\nСоздай новую через «➕ Новая сделка».",
            reply_markup=MAIN_MENU,
        )
        return

    await message.answer(f"<b>⏳ Ожидают TVH</b> ({len(trades)}):\n")
    for trade in trades:
        await message.answer(
            format_trade_card(trade, short=True),
            reply_markup=trade_actions_kb(trade["id"], "waiting_entry"),
        )


@router.message(F.text == "📈 Активные")
async def list_active(message: Message) -> None:
    trades = await db.get_trades_by_status(message.from_user.id, ["active"])
    if not trades:
        await message.answer(
            "📈 Нет активных позиций.\n\n"
            "Когда цена дойдёт до TVH — активируй сделку из «⏳ Ожидают TVH».",
            reply_markup=MAIN_MENU,
        )
        return

    await message.answer(f"<b>📈 Активные позиции</b> ({len(trades)}):\n")
    for trade in trades:
        await message.answer(
            format_trade_card(trade, short=True),
            reply_markup=trade_actions_kb(trade["id"], "active"),
        )


@router.message(F.text == "📜 История")
async def list_history(message: Message) -> None:
    trades = await db.get_history(message.from_user.id)
    if not trades:
        await message.answer(
            "📜 История пуста.\n\nЗакрой первую сделку — она появится здесь.",
            reply_markup=MAIN_MENU,
        )
        return

    await message.answer(f"<b>📜 История</b> (последние {len(trades)}):\n")
    for trade in trades:
        await message.answer(
            format_trade_card(trade, short=True),
            reply_markup=history_item_kb(trade["id"]),
        )


@router.message(F.text == "📊 Статистика")
async def show_stats(message: Message) -> None:
    stats = await db.get_stats(message.from_user.id)
    await message.answer(format_stats(stats), reply_markup=MAIN_MENU)


@router.callback_query(F.data.startswith("detail:"))
async def show_detail(callback: CallbackQuery) -> None:
    trade_id = int(callback.data.split(":")[1])
    trade = await db.get_trade(trade_id, callback.from_user.id)
    if not trade:
        await callback.answer("Сделка не найдена", show_alert=True)
        return

    await callback.answer()
    text = format_trade_card(trade)
    kb = trade_actions_kb(trade_id, trade["status"])
    if trade.get("pnl_photo_id"):
        await callback.message.answer_photo(
            trade["pnl_photo_id"],
            caption=text,
            reply_markup=kb if trade["status"] in ("waiting_entry", "active") else None,
        )
    else:
        await callback.message.answer(
            text,
            reply_markup=kb if trade["status"] in ("waiting_entry", "active") else None,
        )


@router.callback_query(F.data == "back_menu")
async def back_menu(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.answer("Главное меню 👇", reply_markup=MAIN_MENU)
