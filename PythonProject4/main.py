import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart

# ================= НАСТРОЙКИ =================

BOT_TOKEN = "8257418175:AAFgqeCJSAxXaWwlto9Z7eszDRD0ieSxzfk"
LZT_TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzUxMiJ9.eyJzdWIiOjYyOTA2MzYsImlzcyI6Imx6dCIsImlhdCI6MTc3MTU1NDkxOCwianRpIjoiOTM0MTA3Iiwic2NvcGUiOiJiYXNpYyByZWFkIHBvc3QgY29udmVyc2F0ZSBwYXltZW50IGludm9pY2UgY2hhdGJveCBtYXJrZXQiLCJleHAiOjE5MjkyMzQ5MTh9.ExgNkCnzYTIcBavkTIqy7DvczhyG6AgN95OzniXSKW4gco4jf6DTDJZppHNw4MG4FSXzl9iIvAk9jXWm2Zyhp-q_XXy69aKqxb-XFDCIGEbD4JcEIuJwnttrv7_nF_QLIz0o1StYT6IGqbmI0JQqsrO-biNuqSfrx8gsZG7ENDA"

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN пустой")

if not LZT_TOKEN:
    raise ValueError("LZT_TOKEN пустой")

# =============================================

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


seen_ids = set()
active_monitors = {}

# ================== UI =========================

def get_panel():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🟢 miHoYo", callback_data="start_mihoyo"),
                InlineKeyboardButton(text="🟢 Supercell", callback_data="start_supercell"),
            ],
            [
                InlineKeyboardButton(text="🔴 Стоп miHoYo", callback_data="stop_mihoyo"),
                InlineKeyboardButton(text="🔴 Стоп Supercell", callback_data="stop_supercell"),
            ],
            [
                InlineKeyboardButton(text="🚀 Запустить всё", callback_data="start_all"),
                InlineKeyboardButton(text="⛔ Остановить всё", callback_data="stop_all"),
            ],
            [
                InlineKeyboardButton(text="📦 Последние 5 miHoYo", callback_data="last5_mihoyo"),
                InlineKeyboardButton(text="📦 Последние 5 Supercell", callback_data="last5_supercell"),
            ]
        ]
    )

# ================= API =========================

async def fetch_category(session, endpoint, limit=20):
    url = API_BASE + endpoint
    params = {"limit": limit}

    try:
        async with session.get(url, headers=HEADERS, params=params) as response:
            if response.status != 200:
                text = await response.text()
                logging.error(f"API error {response.status}: {text}")
                return {}

            return await response.json()

    except Exception as e:
        logging.error(f"Request error: {e}")
        return {}

# ================= ЛОГИКА =====================

def detect_supercell_game(title):
    t = title.lower()
    if "brawl" in t:
        return "Brawl Stars"
    if "clash royale" in t:
        return "Clash Royale"
    if "clash of clans" in t:
        return "Clash of Clans"
    return "Supercell"

def detect_mihoyo_game(title):
    t = title.lower()
    if "genshin" in t:
        return "Genshin Impact"
    if "star rail" in t:
        return "Honkai Star Rail"
    if "honkai impact" in t:
        return "Honkai Impact"
    if "zenless" in t or "zzz" in t:
        return "Zenless Zone Zero"
    return "miHoYo"

def extract_trophies(title):
    match = re.search(r"(\d+)\s*(🏆|troph|куб)", title.lower())
    if match:
        return match.group(1)
    return None

def format_lot(item, category):
    lot_id = item.get("item_id")
    title = item.get("title", "Без названия")
    price = item.get("price", "N/A")

    link = f"https://lzt.market/{lot_id}"

    if category == "supercell":
        game = detect_supercell_game(title)
        trophies = extract_trophies(title)

        text = (
            f"🆕 {game}\n"
            f"📌 {title}\n"
            f"💰 {price}\n"
        )

        if trophies:
            text += f"🏆 {trophies} кубков\n"

        text += f"🔗 {link}"
    else:
        game = detect_mihoyo_game(title)

        text = (
            f"🆕 {game}\n"
            f"📌 {title}\n"
            f"💰 {price}\n"
            f"🔗 {link}"
        )

    return text

# ================= МОНИТОРИНГ =================

async def monitor(chat_id, endpoint, category):
    async with aiohttp.ClientSession() as session:
        while True:
            data = await fetch_category(session, endpoint)
            items = data.get("items", [])

            for item in items:
                lot_id = item.get("item_id")

                if not lot_id or lot_id in seen_ids:
                    continue

                seen_ids.add(lot_id)

                text = format_lot(item, category)
                await bot.send_message(chat_id, text)

            await asyncio.sleep(CHECK_INTERVAL)

# ================= CALLBACKS ==================

@dp.message(CommandStart())
async def start_handler(message: Message):
    await message.answer("🎛 Панель управления", reply_markup=get_panel())

async def start_monitor(callback, key, endpoint, category):
    chat_id = callback.message.chat.id

    if chat_id not in active_monitors:
        active_monitors[chat_id] = {}

    if key in active_monitors[chat_id]:
        await callback.answer("Уже запущено")
        return

    task = asyncio.create_task(monitor(chat_id, endpoint, category))
    active_monitors[chat_id][key] = task

    await callback.answer("Запущено")

@dp.callback_query(F.data == "start_mihoyo")
async def start_mihoyo(callback: CallbackQuery):
    await start_monitor(callback, "mihoyo", "/mihoyo", "mihoyo")

@dp.callback_query(F.data == "start_supercell")
async def start_supercell(callback: CallbackQuery):
    await start_monitor(callback, "supercell", "/supercell", "supercell")

@dp.callback_query(F.data == "start_all")
async def start_all(callback: CallbackQuery):
    await start_mihoyo(callback)
    await start_supercell(callback)

@dp.callback_query(F.data == "stop_all")
async def stop_all(callback: CallbackQuery):
    chat_id = callback.message.chat.id

    if chat_id in active_monitors:
        for task in active_monitors[chat_id].values():
            task.cancel()
        active_monitors[chat_id].clear()

    await callback.answer("Остановлено")

# ===== Последние 5 =====

async def send_last5(callback, endpoint, category):
    chat_id = callback.message.chat.id

    async with aiohttp.ClientSession() as session:
        data = await fetch_category(session, endpoint, limit=5)
        items = data.get("items", [])

        if not items:
            await bot.send_message(chat_id, "⚠ Лоты не найдены.")
        else:
            for item in items[:5]:
                text = format_lot(item, category)
                await bot.send_message(chat_id, text)

    await callback.answer("Готово")

@dp.callback_query(F.data == "last5_mihoyo")
async def last5_mihoyo(callback: CallbackQuery):
    await send_last5(callback, "/mihoyo", "mihoyo")

@dp.callback_query(F.data == "last5_supercell")
async def last5_supercell(callback: CallbackQuery):
    await send_last5(callback, "/supercell", "supercell")

# ================= ЗАПУСК =====================

async def main():
    logging.info("🚀 Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
