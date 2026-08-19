import asyncio
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, FSInputFile, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.filters import Command
import yt_dlp

load_dotenv()
TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = os.getenv('ADMIN_ID')

bot = Bot(token=TOKEN)
dp = Dispatcher()

user_searches = {}


def search_youtube(query, limit=30):
    ydl_opts = {'extract_flat': True, 'quiet': True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
        return info['entries']


def get_page_content(chat_id, query, page=0):
    results = user_searches[chat_id]['results']
    start = page * 10
    end = start + 10
    page_results = results[start:end]

    text = f"🔍 \"{query}\"\n\n"
    for i, video in enumerate(page_results):
        title = video.get('title', 'Nomsiz')
        text += f"{start + i + 1}. {title}\n"

    builder = InlineKeyboardBuilder()

    music_buttons = []
    for i, video in enumerate(page_results):
        music_buttons.append(InlineKeyboardButton(text=f"🎵 {start + i + 1}", callback_data=f"dl_{video['id']}"))

    builder.row(*music_buttons[:5])
    if len(music_buttons) > 5:
        builder.row(*music_buttons[5:])

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text=f"« {start - 9} - {start}", callback_data=f"page_{page - 1}"))
    if end < len(results):
        nav_buttons.append(InlineKeyboardButton(text=f"» {end + 1} - {end + 10}", callback_data=f"page_{page + 1}"))

    if nav_buttons:
        builder.row(*nav_buttons)

    return text, builder.as_markup()


async def download_audio_file(video_id):
    url = f"https://www.youtube.com/watch?v={video_id}"
    file_path = f"{video_id}.mp3"

    ydl_opts = {
        'format': 'bestaudio[ext=m4a]/bestaudio/best',
        'outtmpl': file_path,
        'quiet': True,
        'noplaylist': True,
        'js_runtimes': {'node': {}},
        'remote_components': ['ejs:github'],
        'extractor_args': {'youtube': ['player_client=android']}
    }

    def download():
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            return info.get('title', 'Musiqa')

    title = await asyncio.to_thread(download)
    return file_path, title


@dp.message(Command("start"))
async def start(message: Message):
    await message.answer("👋 Xush kelibsiz, {name}!\n"
                         "🎧 Menga istalgan xonanda yoki musiqa nomini yuboring va men uni topib beraman!")

    if ADMIN_ID:
        user_name = message.from_user.full_name
        user_id = message.from_user.id
        username = f"@{message.from_user.username}" if message.from_user.username else "Username yo'q"

        admin_text = (
            f"🔔 Botingizga yangi odam kirdi!\n\n"
            f"👤 Ism: {user_name}\n"
            f"🔗 Username: {username}\n"
            f"🆔 ID: {user_id}"
        )
        try:
            await bot.send_message(chat_id=ADMIN_ID, text=admin_text)
        except Exception as e:
            print(f"Adminga xabar yuborishda xato: {e}")


@dp.message()
async def search_handler(message: Message):
    query = message.text
    wait_msg = await message.answer(f"🔎 \"{query}\" qidirilmoqda...")

    results = search_youtube(query, limit=30)

    if not results:
        await wait_msg.edit_text("Hech narsa topilmadi. 😞")
        return

    user_searches[message.chat.id] = {
        'query': query,
        'results': results,
        'page': 0
    }

    text, markup = get_page_content(message.chat.id, query, page=0)
    await wait_msg.delete()
    await message.reply(text, reply_markup=markup)


@dp.callback_query(F.data.startswith("page_"))
async def pagination_handler(call: CallbackQuery):
    page = int(call.data.split("_")[1])
    chat_id = call.message.chat.id

    if chat_id in user_searches:
        user_searches[chat_id]['page'] = page
        query = user_searches[chat_id]['query']
        text, markup = get_page_content(chat_id, query, page)
        await call.message.edit_text(text, reply_markup=markup)

    await call.answer()


@dp.callback_query(F.data.startswith("dl_"))
async def download_handler(call: CallbackQuery):
    video_id = call.data[3:]

    wait_msg = await call.message.answer("⌛️")
    await call.answer()

    try:
        file_path, title = await download_audio_file(video_id)

        audio_file = FSInputFile(file_path)

        await bot.send_audio(
            chat_id=call.message.chat.id,
            audio=audio_file,
            title=title,
            caption="⚡️ @anymusic_bot orqali yuklandi!"
        )
        await wait_msg.delete()

        if os.path.exists(file_path):
            os.remove(file_path)

    except Exception as e:
        await wait_msg.edit_text("❌ Yuklashda xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.")
        print(f"Xato: {e}")


async def main():
    print("Bot 100% tayyor holatda ishga tushdi...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())