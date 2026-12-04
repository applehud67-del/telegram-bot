import asyncio
import os
import tempfile
import subprocess
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = "BOT_TOKEN"  # Замените на токен от @BotFather
ALLOWED_EXTENSIONS = {".txt", ".lua", ".luau"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 МБ

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

USER_STATE: dict[int, dict] = {}

# ---------- Клавиатуры ----------
def ask_buttons() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Да, отправь исправленный", callback_data="fix_yes")
    kb.button(text="❌ Нет, заново", callback_data="fix_no")
    kb.adjust(2)
    return kb.as_markup()

# ---------- /start ----------
@dp.message(CommandStart())
async def cmd_start(message: Message):
    USER_STATE.pop(message.from_user.id, None)
    await message.answer(
        "👋 Привет!\n\n"
        "Скинь файл с кодом (<b>.txt</b>, <b>.lua</b> или <b>.luau</b>).\n\n"
        "Я проверю:\n"
        "• баланс скобок <code>() [] {}</code>\n"
        "• незакрытые блоки (<code>function / if / for / while / do</code>)\n"
        "• незакрытые кавычки\n"
        "• строгий синтаксис Luau (Roblox Studio)\n\n"
        "Если найду ошибки — предложу прислать исправленный вариант.",
        parse_mode="HTML",
    )

# ---------- Приём файла ----------
@dp.message(F.document)
async def handle_document(message: Message):
    doc = message.document
    filename = doc.file_name or ""
    ext = Path(filename).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        await message.answer(
            f"❌ Файл <b>{filename}</b> не поддерживается.\n"
            "Разрешены: <b>.txt</b>, <b>.lua</b>, <b>.luau</b>",
            parse_mode="HTML",
        )
        return

    if doc.file_size and doc.file_size > MAX_FILE_SIZE:
        await message.answer("❌ Файл больше 5 МБ.")
        return

    tmp_dir = tempfile.mkdtemp()
    file_path = os.path.join(tmp_dir, filename)
    await bot.download(doc, destination=file_path)

    try:
        raw = Path(file_path).read_bytes()
        text = decode_bytes(raw)
        if text is None:
            await message.answer("❌ Не удалось определить кодировку файла.")
            return

        # 1. Проверка скобок и блоков
        errors = analyze(text, ext)

        # 2. Проверка Luau (только для .lua и .luau)
        luau_report = ""
        if ext in (".lua", ".luau"):
            luau_report = check_luau(file_path)

        # Убираем escape_html для наших сообщений об ошибках, чтобы <code> работал
        lines_report = ""
        if errors:
            lines_report = "\n".join(
                f"• строка <b>{e['line']}</b>: {e['msg']}" for e in errors
            )

        has_luau_errors = luau_report and "✅" not in luau_report

        if not errors and not has_luau_errors:
            await message.answer(
                f"✅ <b>Ошибок не найдено!</b>\n"
                f"Файл <code>{filename}</code> прошёл проверку.",
                parse_mode="HTML",
            )
            USER_STATE.pop(message.from_user.id, None)
            return

        # Если есть ошибки — формируем сообщение
        fixed_text = auto_fix(text, ext, errors)
        USER_STATE[message.from_user.id] = {
            "filename": filename,
            "ext": ext,
            "errors": errors,
            "fixed": fixed_text,
        }

        full_report = f"❌ <b>Найдены проблемы:</b>\n\n"
        if errors:
            full_report += f"<b>Ошибки скобок/блоков ({len(errors)}):</b>\n{lines_report}\n\n"
        if has_luau_errors:
            full_report += f"<b>Ошибки синтаксиса Luau:</b>\n{luau_report}\n\n"
        
        full_report += "Хочешь, пришлю исправленный вариант?"

        await message.answer(
            full_report,
            parse_mode="HTML",
            reply_markup=ask_buttons(),
        )
    finally:
        try:
            os.remove(file_path)
            os.rmdir(tmp_dir)
        except OSError:
            pass

# ---------- Кнопки ----------
@dp.callback_query(F.data == "fix_yes")
async def on_fix_yes(cb: CallbackQuery):
    state = USER_STATE.get(cb.from_user.id)
    if not state:
        await cb.message.edit_text("⌛️ Сессия устарела. Скинь файл заново.")
        await cb.answer()
        return

    fixed = state["fixed"]
    filename = state["filename"]
    ext = state["ext"]
    errors = state["errors"]

    lines_report = "\n".join(
        f"• строка <b>{e['line']}</b>: {e['msg']}" for e in errors
    )

    code_block = f"<pre><code class='language-{ext.lstrip('.')}'>{escape_html(fixed)}</code></pre>"

    header = (
        f"🛠 <b>Исправленный код</b>\n"
        f"Файл: <code>{filename}</code>\n"
        f"Исправлено мест: <b>{len(errors)}</b>\n\n"
        f"{lines_report}\n\n"
    )

    await cb.message.edit_text(header, parse_mode="HTML")

    for chunk in split_message(code_block, 3900):
        await cb.message.answer(chunk, parse_mode="HTML")

    await cb.message.answer_document(
        input_file=("fixed_" + filename, fixed.encode("utf-8")),
        caption="📎 Готовый исправленный файл",
    )

    await cb.answer("Готово!")
    USER_STATE.pop(cb.from_user.id, None)

@dp.callback_query(F.data == "fix_no")
async def on_fix_no(cb: CallbackQuery):
    USER_STATE.pop(cb.from_user.id, None)
    await cb.message.edit_text("👌 Ок, начнём заново. Скинь файл для проверки.")
    await cb.answer()

# ---------- Проверка Luau ----------
def check_luau(file_path: str) -> str:
    """Проверка синтаксиса Luau через luau-analyze."""
    try:
        proc = subprocess.run(
            ["luau-analyze", "--formatter=plain", file_path],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except FileNotFoundError:
        return "⚠️ <b>luau-analyze не установлен на сервере.</b>"

    if proc.returncode == 0:
        return "✅ <b>Синтаксис Luau в порядке.</b>"

    output = (proc.stdout or "") + (proc.stderr or "")
    if not output.strip():
        return "❌ <b>Luau нашёл ошибки, но не вернул текст.</b>"

    if len(output) > 3000:
        output = output[:3000] + "\n... (вывод обрезан)"

    return f"<pre>{escape_html(output.strip())}</pre>"

# ---------- Логика анализа скобок и блоков ----------
OPEN_BRACKETS = {"(": ")", "[": "]", "{": "}"}
CLOSE_BRACKETS = {v: k for k, v in OPEN_BRACKETS.items()}

def analyze(text: str, ext: str) -> list[dict]:
    errors: list[dict] = []
    stack: list[dict] = []

    in_string: str | None = None
    in_string_start_line = 0
    in_comment_line = False
    in_block_comment = False
    i = 0
    line = 1
    n = len(text)

    def push(val, kind, line_no):
        stack.append({"kind": kind, "val": val, "line": line_no})

    while i < n:
        c = text[i]

        if c == "\n":
            line += 1
            in_comment_line = False
            i += 1
            continue

        if in_block_comment:
            if text.startswith("]]", i):
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        if in_comment_line:
            i += 1
            continue

        if c == "-" and text.startswith("--", i):
            if text.startswith("--[[", i):
                in_block_comment = True
                i += 4
                continue
            in_comment_line = True
            i += 1
            continue

        if in_string:
            if c == "\\":
                i += 2
                continue
            if text.startswith(in_string, i):
                if in_string == "[":
                    if text.startswith("]]", i):
                        i += 2
                        in_string = None
                        continue
                else:
                    i += len(in_string)
                    in_string = None
                    continue
            i += 1
            continue

        if c in ("'", '"'):
            in_string = c
            in_string_start_line = line
            i += 1
            continue

        if text.startswith("[[", i):
            in_string = "["
            in_string_start_line = line
            i += 2
            continue

        if c in OPEN_BRACKETS:
            push(c, "bracket", line)
            i += 1
            continue

        if c in CLOSE_BRACKETS:
            want_open = CLOSE_BRACKETS[c]
            if not stack or stack[-1]["kind"] != "bracket" or stack[-1]["val"] != want_open:
                errors.append({
                    "line": line,
                    "msg": f"лишняя закрывающая скобка <code>{c}</code>",
                })
            else:
                stack.pop()
            i += 1
            continue

        if ext in (".lua", ".luau") and (c.isalpha() or c == "_"):
            j = i
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            word = text[i:j]

            if word in ("then", "else", "elseif"):
                pass
            elif word in ("function", "if", "for", "while", "do", "repeat"):
                push(word, "block", line)
            elif word == "end":
                found = False
                for idx in range(len(stack) - 1, -1, -1):
                    if stack[idx]["kind"] == "block":
                        if stack[idx]["val"] == "repeat":
                            break
                        stack.pop(idx)
                        found = True
                        break
                if not found:
                    errors.append({
                        "line": line,
                        "msg": "лишний <code>end</code>",
                    })
            elif word == "until":
                found = False
                for idx in range(len(stack) - 1, -1, -1):
                    if stack[idx]["kind"] == "block":
                        if stack[idx]["val"] == "repeat":
                            stack.pop(idx)
                            found = True
                        break
                if not found:
                    errors.append({
                        "line": line,
                        "msg": "лишний <code>until</code>",
                    })

            i = j
            continue

        i += 1

    if in_string:
        errors.append({
            "line": in_string_start_line,
            "msg": f"не закрыта строка (кавычка)",
        })

    for item in stack:
        if item["kind"] == "bracket":
            closing = OPEN_BRACKETS[item["val"]]
            errors.append({
                "line": item["line"],
                "msg": f"не закрыта <code>{item['val']}</code> (нужна <code>{closing}</code>)",
            })
        else:
            errors.append({
                "line": item["line"],
                "msg": f"не закрыт блок <code>{item['val']}</code> (нужен <code>end</code>)",
            })

    errors.sort(key=lambda e: e["line"])
    return errors

# ---------- Авто-исправление ----------
def auto_fix(text: str, ext: str, errors: list[dict]) -> str:
    fixed_lines = text.splitlines()

    # 1. Сначала исправляем незакрытые скобки (вставляем прямо в строку)
    for e in errors:
        msg = e["msg"]
        if "не закрыта <code>" in msg:
            ch = msg.split("не закрыта <code>")[1].split("</code>")[0]
            closing = OPEN_BRACKETS[ch]
            ln = e["line"] - 1
            if 0 <= ln < len(fixed_lines):
                fixed_lines[ln] = fixed_lines[ln] + closing

    # 2. Убираем лишние скобки/энды в конце файла
    for e in reversed(errors):
        if "лишняя закрывающая" in e["msg"]:
            ln = e["line"] - 1
            if 0 <= ln < len(fixed_lines):
                fixed_lines[ln] = "-- [FIXED: лишняя скобка] " + fixed_lines[ln]

    # 3. Добавляем незакрытые энды (если это блоки)
    missing_ends = []
    for e in errors:
        msg = e["msg"]
        if "не закрыт блок" in msg:
            word = msg.split("не закрыт блок <code>")[1].split("</code>")[0]
            if word == "repeat":
                missing_ends.append("until true")
            else:
                missing_ends.append("end")

    if missing_ends:
        fixed_lines.append("")
        fixed_lines.append("-- === авто-исправление: добавлены недостающие end ===")
        fixed_lines.extend(missing_ends)

    return "\n".join(fixed_lines) + ("\n" if text.endswith("\n") else "")

# ---------- Утилиты ----------
def decode_bytes(data: bytes) -> str | None:
    for enc in ("utf-8", "cp1251", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return None

def escape_html(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def split_message(s: str, limit: int) -> list[str]:
    if len(s) <= limit:
        return [s]
    parts = []
    while len(s) > limit:
        cut = s.rfind("\n", 0, limit)
        if cut == -1:
            cut = limit
        parts.append(s[:cut])
        s = s[cut:]
    parts.append(s)
    return parts

# ---------- Запуск ----------
async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())