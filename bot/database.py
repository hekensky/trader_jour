from __future__ import annotations

import os
from datetime import datetime
from typing import Any
from urllib.parse import urlparse, urlunparse

import aiosqlite

DB_PATH = os.getenv("DB_PATH", "trader_journal.db")

# waiting_entry — ждём входа по TVH
# active — вошли, позиция открыта
# closed_tp — закрыто по тейку
# closed_sl — закрыто по стопу
# cancelled — не дошло до TVH, отменено

CREATE_TABLE_SQLITE = """
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    ticker TEXT NOT NULL,
    entry_price REAL NOT NULL,
    stop_loss REAL NOT NULL,
    take_profit REAL NOT NULL,
    open_reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting_entry',
    close_reason TEXT,
    pnl_photo_id TEXT,
    risk_reward REAL,
    created_at TEXT NOT NULL,
    closed_at TEXT
)
"""

CREATE_TABLE_PG = """
CREATE TABLE IF NOT EXISTS trades (
    id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    ticker TEXT NOT NULL,
    entry_price DOUBLE PRECISION NOT NULL,
    stop_loss DOUBLE PRECISION NOT NULL,
    take_profit DOUBLE PRECISION NOT NULL,
    open_reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting_entry',
    close_reason TEXT,
    pnl_photo_id TEXT,
    risk_reward DOUBLE PRECISION,
    created_at TEXT NOT NULL,
    closed_at TEXT
)
"""


def _normalize_database_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme == "postgres":
        parsed = parsed._replace(scheme="postgresql")
    return urlunparse(parsed)


def _use_postgres() -> bool:
    return bool(os.getenv("DATABASE_URL"))


async def init_db() -> None:
    if _use_postgres():
        import asyncpg

        pool = await _get_pg_pool()
        async with pool.acquire() as conn:
            await conn.execute(CREATE_TABLE_PG)
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trades_user_status ON trades(user_id, status)"
            )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(CREATE_TABLE_SQLITE)
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_trades_user_status ON trades(user_id, status)"
        )
        await db.commit()


_pg_pool = None


async def _get_pg_pool():
    global _pg_pool
    if _pg_pool is None:
        import asyncpg

        url = _normalize_database_url(os.environ["DATABASE_URL"])
        _pg_pool = await asyncpg.create_pool(url, min_size=1, max_size=5)
    return _pg_pool


async def create_trade(
    user_id: int,
    ticker: str,
    entry_price: float,
    stop_loss: float,
    take_profit: float,
    open_reason: str,
    risk_reward: float,
) -> int:
    now = datetime.utcnow().isoformat()
    if _use_postgres():
        pool = await _get_pg_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO trades (
                    user_id, ticker, entry_price, stop_loss, take_profit,
                    open_reason, status, risk_reward, created_at
                ) VALUES ($1, $2, $3, $4, $5, $6, 'waiting_entry', $7, $8)
                RETURNING id
                """,
                user_id,
                ticker.upper(),
                entry_price,
                stop_loss,
                take_profit,
                open_reason,
                risk_reward,
                now,
            )
            return row["id"]

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO trades (
                user_id, ticker, entry_price, stop_loss, take_profit,
                open_reason, status, risk_reward, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'waiting_entry', ?, ?)
            """,
            (
                user_id,
                ticker.upper(),
                entry_price,
                stop_loss,
                take_profit,
                open_reason,
                risk_reward,
                now,
            ),
        )
        await db.commit()
        return cursor.lastrowid


async def get_trade(trade_id: int, user_id: int) -> dict[str, Any] | None:
    if _use_postgres():
        pool = await _get_pg_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM trades WHERE id = $1 AND user_id = $2",
                trade_id,
                user_id,
            )
            return dict(row) if row else None

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM trades WHERE id = ? AND user_id = ?",
            (trade_id, user_id),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_trades_by_status(user_id: int, statuses: list[str]) -> list[dict[str, Any]]:
    if _use_postgres():
        pool = await _get_pg_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM trades
                WHERE user_id = $1 AND status = ANY($2::text[])
                ORDER BY created_at DESC
                """,
                user_id,
                statuses,
            )
            return [dict(r) for r in rows]

    placeholders = ",".join("?" * len(statuses))
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            f"""
            SELECT * FROM trades
            WHERE user_id = ? AND status IN ({placeholders})
            ORDER BY created_at DESC
            """,
            (user_id, *statuses),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_history(user_id: int, limit: int = 20) -> list[dict[str, Any]]:
    if _use_postgres():
        pool = await _get_pg_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM trades
                WHERE user_id = $1 AND status IN ('closed_tp', 'closed_sl', 'cancelled')
                ORDER BY closed_at DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [dict(r) for r in rows]

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT * FROM trades
            WHERE user_id = ? AND status IN ('closed_tp', 'closed_sl', 'cancelled')
            ORDER BY closed_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def update_trade_status(
    trade_id: int,
    user_id: int,
    status: str,
    close_reason: str | None = None,
    pnl_photo_id: str | None = None,
) -> bool:
    now = datetime.utcnow().isoformat()
    if _use_postgres():
        pool = await _get_pg_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE trades
                SET status = $1, close_reason = $2, pnl_photo_id = $3, closed_at = $4
                WHERE id = $5 AND user_id = $6
                """,
                status,
                close_reason,
                pnl_photo_id,
                now,
                trade_id,
                user_id,
            )
            return result.endswith("1")

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            UPDATE trades
            SET status = ?, close_reason = ?, pnl_photo_id = ?, closed_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (status, close_reason, pnl_photo_id, now, trade_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def activate_trade(trade_id: int, user_id: int) -> bool:
    if _use_postgres():
        pool = await _get_pg_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE trades SET status = 'active'
                WHERE id = $1 AND user_id = $2 AND status = 'waiting_entry'
                """,
                trade_id,
                user_id,
            )
            return result.endswith("1")

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            UPDATE trades SET status = 'active'
            WHERE id = ? AND user_id = ? AND status = 'waiting_entry'
            """,
            (trade_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_stats(user_id: int) -> dict[str, Any]:
    if _use_postgres():
        pool = await _get_pg_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) AS total_closed,
                    SUM(CASE WHEN status = 'closed_tp' THEN 1 ELSE 0 END) AS wins,
                    SUM(CASE WHEN status = 'closed_sl' THEN 1 ELSE 0 END) AS losses,
                    SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled,
                    AVG(CASE WHEN status IN ('closed_tp', 'closed_sl') THEN risk_reward END) AS avg_rr
                FROM trades
                WHERE user_id = $1 AND status IN ('closed_tp', 'closed_sl', 'cancelled')
                """,
                user_id,
            )
            return dict(row) if row else {}

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT
                COUNT(*) AS total_closed,
                SUM(CASE WHEN status = 'closed_tp' THEN 1 ELSE 0 END) AS wins,
                SUM(CASE WHEN status = 'closed_sl' THEN 1 ELSE 0 END) AS losses,
                SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled,
                AVG(CASE WHEN status IN ('closed_tp', 'closed_sl') THEN risk_reward END) AS avg_rr
            FROM trades
            WHERE user_id = ? AND status IN ('closed_tp', 'closed_sl', 'cancelled')
            """,
            (user_id,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else {}
