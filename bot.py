import os
import asyncio
import logging
import tempfile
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
        "Отправь `.lua` или `.txt` файл — получишь отчёт файлом!\n\n"
        "Что проверяю:\n"
        "✅ Скобки `()` `{}` `[]`\n"
        "✅ Блоки `if/then/end`, `function/end`, `while/do/end`\n"
        "✅ Строки и комментарии\n"
        "✅ Roblox API (устаревшие вызовы)\n"
        "✅ Операторы и выражения",
        parse_mode='Markdown'
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Помощь*\n\n"
        "• Отправь `.lua` или `.txt` файл\n"
        "• Или напиши Lua код прямо в чат\n"
        "• Получишь отчёт `.txt` файлом\n\n"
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

    msg = await update.message.reply_text("⏳ Жду пока файл загрузится полностью...")
    await asyncio.sleep(5)
    await msg.edit_text("🔍 Анализирую...")

    file = await doc.get_file()
    content = await file.download_as_bytearray()

    try:
        code = content.decode('utf-8')
    except UnicodeDecodeError:
        try:
            code = content.decode('latin-1')
        except Exception:
            await msg.edit_text("❌ Не удалось прочитать файл (проблема с кодировкой)")
            return

    result = checker.check(code, filename)
    await msg.delete()
    await send_result_as_file(update, result, filename)

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text.startswith('/') or len(text) < 3:
        return

    msg = await update.message.reply_text("⏳ Жду пока сообщение дойдёт полностью...")
    await asyncio.sleep(5)
    await msg.edit_text("🔍 Анализирую...")

    result = checker.check(text, "input.lua")
    await msg.delete()
    await send_result_as_file(update, result, "input.lua")

async def send_result_as_file(update: Update, result: dict, name: str):
    errors = result['errors']
    warnings = result['warnings']
    info = result['info']

    lines = []
    lines.append(f"=== ОТЧЁТ ПРОВЕРКИ: {name} ===\n")

    if not errors and not warnings:
        lines.append("✅ Синтаксических ошибок не найдено!\n")
    else:
        if errors:
            lines.append(f"❌ ОШИБКИ ({len(errors)}):")
            for e in errors:
                lines.append(f"  Строка {e['line']:>4}: {e['message']}")
            lines.append("")

        if warnings:
            lines.append(f"⚠️  ПРЕДУПРЕЖДЕНИЯ ({len(warnings)}):")
            for w in warnings:
                lines.append(f"  Строка {w['line']:>4}: {w['message']}")
            lines.append("")

    lines.append("📊 СТАТИСТИКА:")
    for k, v in info.items():
        lines.append(f"  {k}: {v}")

    report = "\n".join(lines)

    # Отправляем как txt файл
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write(report)
        tmp_path = f.name

    status = "✅ Ошибок нет" if not errors else f"❌ Найдено ошибок: {len(errors)}"
    if warnings:
        status += f" | ⚠️ Предупреждений: {len(warnings)}"

    with open(tmp_path, 'rb') as f:
        await update.message.reply_document(
            document=f,
            filename=f"report_{name.replace('.lua','').replace('.txt','')}.txt",
            caption=status
        )

    os.unlink(tmp_path)

def main():
    token = os.environ.get('BOT_TOKEN')
    if not token:
        raise ValueError("BOT_TOKEN не задан!")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_file))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("Бот запущен!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
