# 🤖 Lua Roblox Syntax Checker Bot

Telegram-бот для проверки синтаксиса Lua/Roblox скриптов.

## Что проверяет

- ✅ Скобки `()` `{}` `[]` — каждую открытую/закрытую
- ✅ Блоки `if/then/end`, `while/do/end`, `for/do/end`, `repeat/until`, `function/end`
- ✅ Строки в кавычках (незакрытые)
- ✅ Многострочные строки `[[` и комментарии `--[[`
- ✅ Операторы `=` вместо `==` в условиях
- ✅ Устаревшие Roblox API: `wait()`, `spawn()`, `delay()`
- ✅ Двойные запятые, пустые условия
- ✅ Анонимные функции без присваивания

## Деплой на Railway

1. Загрузи все файлы в GitHub репозиторий
2. Зайди на [railway.app](https://railway.app)
3. New Project → Deploy from GitHub
4. Выбери репозиторий
5. Добавь переменную окружения:
   - `BOT_TOKEN` = токен от @BotFather

## Локальный запуск

```bash
pip install -r requirements.txt
export BOT_TOKEN=your_token_here
python bot.py
```

## Файлы

- `bot.py` — основной файл бота
- `lua_checker.py` — движок проверки синтаксиса
- `requirements.txt` — зависимости
- `railway.toml` — конфиг Railway
- `Procfile` — команда запуска
