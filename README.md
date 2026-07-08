# Журнал трейдера — Telegram бот

Бот для ведения торгового журнала: фиксация идей, отслеживание позиций и анализ результатов.

## Возможности

- **Новая сделка** — тикер, TVH, стоп, тейк, комментарий (почему открываешь)
- **Ожидают TVH** — сделки, где цена ещё не дошла до точки входа
- **Активные** — открытые позиции после входа по TVH
- **Закрытие** — по тейку или стопу со скрином PnL и разбором
- **Отмена** — если не дошло до TVH, с указанием причины
- **История** — все закрытые и отменённые сделки
- **Статистика** — win rate, количество тейков/стопов, средний R:R

## Быстрый старт

### 1. Создай бота в Telegram

1. Открой [@BotFather](https://t.me/BotFather)
2. Отправь `/newbot` и следуй инструкциям
3. Скопируй токен

### 2. Установка

```bash
cd ~/Projects/trader-journal-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Вставь токен в .env
```

### 3. Запуск

```bash
python -m bot.main
```

## Структура сделки

| Поле | Описание |
|------|----------|
| Тикер | BTCUSDT, AAPL и т.д. |
| TVH | Точка входа |
| SL | Стоп-лосс |
| TP | Тейк-профит |
| Идея | Почему открываешь |
| R:R | Автоматический расчёт risk/reward |

## Жизненный цикл

```
Новая сделка → ⏳ Ждёт TVH → 📈 Активна → 🎯 Тейк / 🛑 Стоп
                    ↓
              🚫 Не дошло до TVH
```

## Деплой на Render

Бот работает как **Background Worker** (polling) + **PostgreSQL** для хранения данных.

### 1. Залей код на GitHub

```bash
cd ~/Projects/trader-journal-bot
git add .
git commit -m "Initial commit: trader journal bot"
git remote add origin https://github.com/<твой-username>/trader-journal-bot.git
git push -u origin main
```

### 2. Создай сервис на Render

1. Зайди на [render.com](https://render.com) → **New** → **Blueprint**
2. Подключи GitHub-репозиторий
3. Render подхватит `render.yaml` и создаст:
   - **Worker** `trader-journal-bot`
   - **PostgreSQL** `trader-journal-db`
4. При деплое добавь переменную окружения:
   - `BOT_TOKEN` — токен от [@BotFather](https://t.me/BotFather)
5. Нажми **Apply** и дождись деплоя

`DATABASE_URL` Render проставит автоматически из базы.

### 3. Проверка

Когда в логах Worker появится `Бот запущен`, открой бота в Telegram и отправь `/start`.

> **Важно:** не запускай бота локально и на Render одновременно с одним токеном — Telegram будет конфликтовать.
