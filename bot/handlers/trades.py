from __future__ import annotations

import random

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot import database as db
from bot.keyboards import CANCEL_KB, MAIN_MENU, trade_actions_kb
from bot.states import CancelTrade, CloseTrade, CreateTrade
from bot.utils import (
    LOSS_MESSAGES,
    VICTORY_MESSAGES,
    calc_risk_reward,
    format_trade_card,
)

router = Router()

CANCEL_TEXT = "❌ Отмена"


@router.message(F.text == "➕ Новая сделка")
async def start_create_trade(message: Message, state: FSMContext) -> None:
    await state.set_state(CreateTrade.ticker)
    await message.answer(
        "📝 <b>Новая сделка</b>\n\nВведи тикер (например: BTCUSDT, AAPL):",
        reply_markup=CANCEL_KB,
    )


@router.message(CreateTrade.ticker, F.text)
async def process_ticker(message: Message, state: FSMContext) -> None:
    if message.text == CANCEL_TEXT:
        await _cancel_flow(message, state)
        return
    ticker = message.text.strip().upper()
    if len(ticker) < 2 or len(ticker) > 20:
        await message.answer("Тикер слишком короткий или длинный. Попробуй ещё раз:")
        return
    await state.update_data(ticker=ticker)
    await state.set_state(CreateTrade.entry_price)
    await message.answer(f"TVH (точка входа) для <b>{ticker}</b>:")


@router.message(CreateTrade.entry_price, F.text)
async def process_entry(message: Message, state: FSMContext) -> None:
    if message.text == CANCEL_TEXT:
        await _cancel_flow(message, state)
        return
    try:
        entry = float(message.text.replace(",", ".").replace(" ", ""))
    except ValueError:
        await message.answer("Введи число, например: 42500 или 0.00045")
        return
    await state.update_data(entry_price=entry)
    await state.set_state(CreateTrade.stop_loss)
    await message.answer("🛑 Стоп-лосс:")


@router.message(CreateTrade.stop_loss, F.text)
async def process_stop(message: Message, state: FSMContext) -> None:
    if message.text == CANCEL_TEXT:
        await _cancel_flow(message, state)
        return
    try:
        stop = float(message.text.replace(",", ".").replace(" ", ""))
    except ValueError:
        await message.answer("Введи число для стоп-лосса:")
        return
    await state.update_data(stop_loss=stop)
    await state.set_state(CreateTrade.take_profit)
    await message.answer("🎯 Тейк-профит:")


@router.message(CreateTrade.take_profit, F.text)
async def process_take(message: Message, state: FSMContext) -> None:
    if message.text == CANCEL_TEXT:
        await _cancel_flow(message, state)
        return
    try:
        take = float(message.text.replace(",", ".").replace(" ", ""))
    except ValueError:
        await message.answer("Введи число для тейк-профита:")
        return
    await state.update_data(take_profit=take)
    await state.set_state(CreateTrade.open_reason)
    await message.answer("💬 Почему открываешь эту сделку? (идея, сетап, контекст)")


@router.message(CreateTrade.open_reason, F.text)
async def process_reason(message: Message, state: FSMContext) -> None:
    if message.text == CANCEL_TEXT:
        await _cancel_flow(message, state)
        return
    reason = message.text.strip()
    if len(reason) < 5:
        await message.answer("Распиши подробнее — минимум несколько слов:")
        return

    data = await state.get_data()
    entry = data["entry_price"]
    stop = data["stop_loss"]
    take = data["take_profit"]
    rr = calc_risk_reward(entry, stop, take)

    trade_id = await db.create_trade(
        user_id=message.from_user.id,
        ticker=data["ticker"],
        entry_price=entry,
        stop_loss=stop,
        take_profit=take,
        open_reason=reason,
        risk_reward=rr,
    )

    trade = await db.get_trade(trade_id, message.from_user.id)
    await state.clear()

    await message.answer(
        "✅ Сделка добавлена в <b>Ожидают TVH</b>\n\n" + format_trade_card(trade),
        reply_markup=MAIN_MENU,
    )
    await message.answer(
        "Когда цена дойдёт до TVH — нажми «Вошёл по TVH»:",
        reply_markup=trade_actions_kb(trade_id, "waiting_entry"),
    )


async def _cancel_flow(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.", reply_markup=MAIN_MENU)


@router.callback_query(F.data.startswith("activate:"))
async def activate_trade(callback: CallbackQuery) -> None:
    trade_id = int(callback.data.split(":")[1])
    ok = await db.activate_trade(trade_id, callback.from_user.id)
    if not ok:
        await callback.answer("Не удалось активировать", show_alert=True)
        return

    trade = await db.get_trade(trade_id, callback.from_user.id)
    await callback.answer("Позиция активна!")
    await callback.message.edit_text(
        "📈 <b>Позиция активна!</b>\n\n" + format_trade_card(trade),
        reply_markup=trade_actions_kb(trade_id, "active"),
    )


@router.callback_query(F.data.startswith("cancel:"))
async def start_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    trade_id = int(callback.data.split(":")[1])
    await state.set_state(CancelTrade.cancel_reason)
    await state.update_data(trade_id=trade_id, close_type="cancelled")
    await callback.answer()
    await callback.message.answer(
        "🚫 Почему не дошло до TVH?\n(не сформировался сетап, ушла цена, передумал и т.д.)",
        reply_markup=CANCEL_KB,
    )


@router.message(CancelTrade.cancel_reason, F.text)
async def process_cancel_reason(message: Message, state: FSMContext) -> None:
    if message.text == CANCEL_TEXT:
        await state.clear()
        await message.answer("Отменено.", reply_markup=MAIN_MENU)
        return

    data = await state.get_data()
    trade_id = data["trade_id"]
    await db.update_trade_status(
        trade_id,
        message.from_user.id,
        "cancelled",
        close_reason=message.text.strip(),
    )
    trade = await db.get_trade(trade_id, message.from_user.id)
    await state.clear()

    await message.answer(
        "📝 Сделка перенесена в историю\n\n" + format_trade_card(trade),
        reply_markup=MAIN_MENU,
    )


@router.callback_query(F.data.startswith("close_tp:"))
async def start_close_tp(callback: CallbackQuery, state: FSMContext) -> None:
    trade_id = int(callback.data.split(":")[1])
    await state.set_state(CloseTrade.close_reason)
    await state.update_data(trade_id=trade_id, close_type="closed_tp")
    await callback.answer()
    await callback.message.answer(
        random.choice(VICTORY_MESSAGES) + "\n\n"
        "💬 Кратко: что сработало? (сетап, уровень, тайминг)",
        reply_markup=CANCEL_KB,
    )


@router.callback_query(F.data.startswith("close_sl:"))
async def start_close_sl(callback: CallbackQuery, state: FSMContext) -> None:
    trade_id = int(callback.data.split(":")[1])
    await state.set_state(CloseTrade.close_reason)
    await state.update_data(trade_id=trade_id, close_type="closed_sl")
    await callback.answer()
    await callback.message.answer(
        random.choice(LOSS_MESSAGES) + "\n\n"
        "💬 Почему не отработало? (ошибка, новости, ложный пробой)",
        reply_markup=CANCEL_KB,
    )


@router.message(CloseTrade.close_reason, F.text)
async def process_close_reason(message: Message, state: FSMContext) -> None:
    if message.text == CANCEL_TEXT:
        await state.clear()
        await message.answer("Отменено.", reply_markup=MAIN_MENU)
        return

    reason = message.text.strip()
    if len(reason) < 5:
        await message.answer("Опиши подробнее:")
        return

    await state.update_data(close_reason=reason)
    await state.set_state(CloseTrade.pnl_photo)
    await message.answer(
        "📸 Пришли скрин PnL (фото).\n"
        "Можно отправить как фото или как файл-изображение.",
        reply_markup=CANCEL_KB,
    )


@router.message(CloseTrade.pnl_photo, F.photo)
async def process_pnl_photo(message: Message, state: FSMContext) -> None:
    photo_id = message.photo[-1].file_id
    await _finish_close(message, state, photo_id)


@router.message(CloseTrade.pnl_photo, F.document)
async def process_pnl_document(message: Message, state: FSMContext) -> None:
    if not message.document.mime_type or not message.document.mime_type.startswith("image/"):
        await message.answer("Нужно изображение (скрин PnL). Попробуй ещё раз:")
        return
    await _finish_close(message, state, message.document.file_id)


async def _finish_close(message: Message, state: FSMContext, photo_id: str) -> None:
    data = await state.get_data()
    trade_id = data["trade_id"]
    close_type = data["close_type"]
    close_reason = data["close_reason"]

    await db.update_trade_status(
        trade_id,
        message.from_user.id,
        close_type,
        close_reason=close_reason,
        pnl_photo_id=photo_id,
    )
    trade = await db.get_trade(trade_id, message.from_user.id)
    await state.clear()

    emoji = "🎯" if close_type == "closed_tp" else "🛑"
    label = "Тейк!" if close_type == "closed_tp" else "Стоп."

    await message.answer(
        f"{emoji} <b>{label}</b> Сделка закрыта и сохранена в истории.\n\n"
        + format_trade_card(trade),
        reply_markup=MAIN_MENU,
    )
    await message.answer_photo(photo_id, caption=f"PnL — #{trade_id} {trade['ticker']}")
