import asyncio
import random
import re
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.enums import ChatType

BOT_TOKEN = "ТВОЙ_ТОКЕН_ЗДЕСЬ"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ---------- Ключевые слова и реакции ----------

# Приветствия
GREETINGS = ["привет", "здарова", "здравствуй", "хай", "hello", "ку", "добрый день", "доброе утро", "добрый вечер"]

# Вопросы
QUESTION_WORDS = ["как", "что", "почему", "зачем", "когда", "где", "кто", "сколько", "?"]

# Просьбы
REQUEST_WORDS = ["помоги", "помочь", "подскажи", "сделай", "дай", "можно", "нужно", "надо"]

# Оскорбления / агрессия
AGGRO_WORDS = ["дурак", "идиот", "тупой", "лох", "дебил", "козёл", "козел", "мудак", "придурок", "ненавижу"]

# Любовь / милости
LOVE_WORDS = ["люблю", "скучаю", "ты классный", "ты лучший", "обнимаю", "целую", "спасибо", "благодарю"]

# Смех
LAUGH_WORDS = ["ахах", "хаха", "лол", "ржу", "смешно", "ха-ха", "ахаха"]

# Согласие
AGREE_WORDS = ["да", "ок", "окей", "хорошо", "ладно", "согласен", "давай"]

# Отказ
DISAGREE_WORDS = ["нет", "не", "нельзя", "не хочу", "отказ"]

# Мат в самом сообщении
MAT_PATTERN = re.compile(r"(бля|хуй|пизд|еба|ебал|сук[аи]|нах|нахуй|долбо|мудак|залуп|пидор|гандон)", re.IGNORECASE)


def contains_any(text: str, words: list) -> bool:
    text_lower = text.lower()
    return any(w in text_lower for w in words)


def generate_response(message_text: str) -> str:
    text = message_text.strip()
    low = text.lower()

    # Пустое сообщение / стикер / фото
    if not text:
        return random.choice([
            "иди нахуй, я не экстрасенс",
            "что это за хуйня? напиши нормально",
            "иди нахуй, я картинки не читаю",
        ])

    # Мат в сообщении
    if MAT_PATTERN.search(text):
        return random.choice([
            "сам иди нахуй",
            "ой, какой дерзкий. иди нахуй",
            "следи за базаром, а то иди нахуй",
            "нахуй ты мне это пишешь?",
            "иди нахуй, выражайся нормально",
        ])

    # Агрессия
    if contains_any(text, AGGRO_WORDS):
        return random.choice([
            "иди нахуй, сам такой",
            "иди нахуй, я тебя не оскорблял",
            "ты нахуй вообще кто? иди нахуй",
            "иди нахуй, философ хуев",
            "сам иди нахуй, умник",
        ])

    # Приветствие
    if contains_any(text, GREETINGS):
        return random.choice([
            "иди нахуй, привет",
            "здарова, иди нахуй",
            "привет, иди нахуй, чего хотел?",
            "и тебе не хворать, иди нахуй",
        ])

    # Вопрос
    if contains_any(text, QUESTION_WORDS):
        return random.choice([
            "иди нахуй, я не гугл",
            "нахуй тебе это знать?",
            "иди нахуй, сам подумай",
            "вопрос хуевый, иди нахуй",
            "не знаю, иди нахуй",
            "отвечу: иди нахуй",
        ])

    # Просьба
    if contains_any(text, REQUEST_WORDS):
        return random.choice([
            "иди нахуй, я тебе не слуга",
            "сам сделай, иди нахуй",
            "иди нахуй с такими просьбами",
            "помогу только одним советом: иди нахуй",
        ])

    # Любовь / милота
    if contains_any(text, LOVE_WORDS):
        return random.choice([
            "иди нахуй, я тебя не люблю",
            "спасибо, но всё равно иди нахуй",
            "мило, но иди нахуй",
            "и я тебя, но иди нахуй",
        ])

    # Смех
    if contains_any(text, LAUGH_WORDS):
        return random.choice([
            "смешно ему, иди нахуй",
            "ржу с тебя, иди нахуй",
            "ха-ха, очень смешно. иди нахуй",
        ])

    # Согласие
    if contains_any(text, AGREE_WORDS) and len(low) <= 5:
        return random.choice([
            "вот и иди нахуй",
            "ок, иди нахуй",
            "молодец, иди нахуй",
        ])

    # Отказ
    if contains_any(text, DISAGREE_WORDS) and len(low) <= 5:
        return random.choice([
            "нет — это иди нахуй",
            "всё равно иди нахуй",
            "иди нахуй, не спорь",
        ])

    # Очень длинное сообщение (простыня)
    if len(text) > 300:
        return random.choice([
            "многа букаф, иди нахуй",
            "ты че, книгу пишешь? иди нахуй",
            "иди нахуй, я это читать не буду",
        ])

    # Очень короткое сообщение
    if len(text) <= 2:
        return random.choice([
            "иди нахуй, че мычишь",
            "иди нахуй, нормально напиши",
        ])

    # Всё остальное
    return random.choice([
        "иди нахуй",
        "иди нахуй, понял?",
        "просто иди нахуй",
        "иди нахуй, мне похуй что ты пишешь",
        "иди нахуй, я занят",
        "иди нахуй и не возвращайся",
        "иди нахуй, вот мой ответ",
    ])


# ---------- Хендлеры ----------

@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}. "
        f"Я бот «иди нахуй». Пиши что угодно — отвечу по существу 😎"
    )


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "Пиши мне в личку или упоминай в чате — получишь ответ по заслугам."
    )


@dp.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def group_handler(message: Message):
    bot_info = await bot.get_me()
    mentioned = f"@{bot_info.username}" in (message.text or "")
    replied_to_bot = (
        message.reply_to_message
        and message.reply_to_message.from_user.id == bot_info.id
    )
    if mentioned or replied_to_bot:
        # Убираем упоминание из текста перед анализом
        clean_text = (message.text or "").replace(f"@{bot_info.username}", "").strip()
        await asyncio.sleep(random.uniform(0.3, 1.0))
        await message.reply(generate_response(clean_text))


@dp.message(F.chat.type == ChatType.PRIVATE)
async def private_handler(message: Message):
    await asyncio.sleep(random.uniform(0.4, 1.2))
    await message.answer(generate_response(message.text or ""))


async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
