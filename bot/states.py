from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class CreateTrade(StatesGroup):
    ticker = State()
    entry_price = State()
    stop_loss = State()
    take_profit = State()
    open_reason = State()


class CloseTrade(StatesGroup):
    close_reason = State()
    pnl_photo = State()


class CancelTrade(StatesGroup):
    cancel_reason = State()
