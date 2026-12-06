import os
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from lua_checker import LuaChecker

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

checker = LuaChecker()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 *Lua Roblox Syntax Checker*\n\n"
        "Отправь мне файл `.lua` или `.txt` и я проверю синтаксис!\n\n"
        "Что проверяю:\n"
        "✅ Скобки `()` `{}` `[]`\n"
        "✅ Блоки `if/then/end`, `do/end`, `function/end`\n"
        "✅ Строки и комментарии\n"
        "✅ Roblox API команды\n"
        "✅ Операторы и выражения\n\n"
        "Также можешь прислать код прямо в чат!",
        parse_mode='Markdown'
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Помощь*\n\n"
        "• Отправь `.lua` или `.txt` файл\n"
        "• Или просто напиши Lua код в чат\n"
        "• Бот найдёт все синтаксические ошибки\n\n"
        "Команды:\n"
        "/start — начало\n"
        "/help — помощь",
        parse_mode='Markdown'
    )

async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    doc = update.message.document
    if not doc:
        return

    filename = doc.file_name or ""
    if not (filename.endswith('.lua') or filename.endswith('.txt')):
        await update.message.reply_text("❌ Поддерживаются только `.lua` и `.txt` файлы!")
        return

    if doc.file_size > 500_000:
        await update.message.reply_text("❌ Файл слишком большой (макс. 500KB)")
        return

    await update.message.reply_text("🔍 Анализирую файл...")

    file = await doc.get_file()
    content = await file.download_as_bytearray()

    try:
        code = content.decode('utf-8')
    except UnicodeDecodeError:
        try:
            code = content.decode('latin-1')
        except Exception:
            await update.message.reply_text("❌ Не удалось прочитать файл (проблема с кодировкой)")
            return

    result = checker.check(code, filename)
    await send_result(update, result, filename)

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text.startswith('/'):
        return

    if len(text) < 3:
        return

    await update.message.reply_text("🔍 Анализирую код...")
    result = checker.check(text, "input.lua")
    await send_result(update, result, "код")

async def send_result(update: Update, result: dict, name: str):
    errors = result['errors']
    warnings = result['warnings']
    info = result['info']

    lines = [f"📋 *Результат проверки: {name}*\n"]

    if not errors and not warnings:
        lines.append("✅ *Синтаксических ошибок не найдено!*\n")
    else:
        if errors:
            lines.append(f"❌ *Ошибки ({len(errors)}):*")
            for e in errors[:20]:
                lines.append(f"  • Строка {e['line']}: {e['message']}")
            if len(errors) > 20:
                lines.append(f"  _...и ещё {len(errors)-20} ошибок_")
            lines.append("")

        if warnings:
            lines.append(f"⚠️ *Предупреждения ({len(warnings)}):*")
            for w in warnings[:10]:
                lines.append(f"  • Строка {w['line']}: {w['message']}")
            if len(warnings) > 10:
                lines.append(f"  _...и ещё {len(warnings)-10} предупреждений_")
            lines.append("")

    if info:
        lines.append("📊 *Статистика:*")
        for k, v in info.items():
            lines.append(f"  • {k}: {v}")

    text = "\n".join(lines)
    if len(text) > 4096:
        text = text[:4000] + "\n\n_...сообщение обрезано_"

    await update.message.reply_text(text, parse_mode='Markdown')

def main():
    token = os.environ.get('BOT_TOKEN')
    if not token:
        raise ValueError("BOT_TOKEN не задан в переменных окружения!")

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_file))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("Бот запущен!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
