from __future__ import annotations

from datetime import datetime

STATUS_LABELS = {
    "waiting_entry": "⏳ Ждёт TVH",
    "active": "📈 Активна",
    "closed_tp": "🎯 Тейк",
    "closed_sl": "🛑 Стоп",
    "cancelled": "🚫 Отменена",
}

VICTORY_MESSAGES = [
    "🏆 Победа! План отработал — дисциплина побеждает.",
    "💪 Отличная сделка! Терпение и точность окупились.",
    "🎯 Тейк взят! Так и работает система.",
    "✨ Чистый тейк. Записываем в актив.",
]

LOSS_MESSAGES = [
    "📉 Стоп сработал. Главное — риск под контролем.",
    "🛑 Минус по плану. Разберём и двигаемся дальше.",
    "💡 Убыток — часть игры. Важно, что стоп был на месте.",
]


def calc_risk_reward(entry: float, stop: float, take: float) -> float:
    risk = abs(entry - stop)
    reward = abs(take - entry)
    if risk == 0:
        return 0.0
    return round(reward / risk, 2)


def format_price(value: float) -> str:
    if value >= 1000:
        return f"{value:,.2f}".replace(",", " ")
    if value >= 1:
        return f"{value:.4f}".rstrip("0").rstrip(".")
    return f"{value:.8f}".rstrip("0").rstrip(".")


def format_datetime(iso_str: str | None) -> str:
    if not iso_str:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return iso_str


def format_trade_card(trade: dict, short: bool = False) -> str:
    status = STATUS_LABELS.get(trade["status"], trade["status"])
    rr = trade.get("risk_reward") or 0

    lines = [
        f"<b>#{trade['id']} {trade['ticker']}</b> — {status}",
        f"TVH: <code>{format_price(trade['entry_price'])}</code>",
        f"SL: <code>{format_price(trade['stop_loss'])}</code> | "
        f"TP: <code>{format_price(trade['take_profit'])}</code>",
        f"R:R ≈ <b>1:{rr}</b>",
    ]

    if not short:
        lines.append(f"\n💬 <i>Идея:</i> {trade['open_reason']}")
        lines.append(f"📅 Создана: {format_datetime(trade['created_at'])}")

        if trade.get("close_reason"):
            lines.append(f"\n📝 <i>Итог:</i> {trade['close_reason']}")
        if trade.get("closed_at"):
            lines.append(f"🔒 Закрыта: {format_datetime(trade['closed_at'])}")

    return "\n".join(lines)


def format_stats(stats: dict) -> str:
    total = stats.get("total_closed") or 0
    wins = stats.get("wins") or 0
    losses = stats.get("losses") or 0
    cancelled = stats.get("cancelled") or 0
    avg_rr = stats.get("avg_rr") or 0

    traded = wins + losses
    win_rate = round(wins / traded * 100, 1) if traded else 0

    return (
        "<b>📊 Статистика журнала</b>\n\n"
        f"Всего закрыто: <b>{total}</b>\n"
        f"🎯 Тейки: <b>{wins}</b>\n"
        f"🛑 Стопы: <b>{losses}</b>\n"
        f"🚫 Не дошло до TVH: <b>{cancelled}</b>\n\n"
        f"Win rate: <b>{win_rate}%</b> ({wins}/{traded})\n"
        f"Средний R:R: <b>1:{round(avg_rr, 2) if avg_rr else 0}</b>"
    )
