"""ShifoAI Telegram boti.
Ishga tushirish:
    pip install python-telegram-bot anthropic
    export BOT_TOKEN=...            # BotFather bergan token
    export WEBAPP_URL=https://...   # shifoai.html joylangan ochiq HTTPS manzil
    export ANTHROPIC_API_KEY=...
    python bot.py
"""
import asyncio
import os
import sqlite3

import anthropic
from telegram import (InlineKeyboardButton, InlineKeyboardMarkup,
                      MenuButtonWebApp, Update, WebAppInfo)
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

TOKEN = os.environ["BOT_TOKEN"]
WEBAPP = os.environ["WEBAPP_URL"]
MODEL = os.environ.get("MODEL", "claude-sonnet-5-5")
FREE = 3  # bepul foydalanishlar soni

ai = anthropic.Anthropic()
db = sqlite3.connect("shifo.db", check_same_thread=False)
db.execute("create table if not exists u(id integer primary key, used integer default 0, paid integer default 0)")

SYSTEM = (
    "Siz klinika yordamchisisiz. Shifokor yozuvidan bemor uchun o'zbek tilida qisqa xulosa tuzing: "
    "tashxis, dorilar (nomi va dozasi), tavsiyalar, qayta ko'rik muddati. "
    "FAQAT yozuvda bor ma'lumotdan foydalaning, hech narsa o'ylab topmang; yozuvda yo'q bo'limni "
    "'ko'rsatilmagan' deb belgilang. Bu qoralama: shifokor tasdiqlaydi."
)


def stats(uid: int):
    db.execute("insert or ignore into u(id) values(?)", (uid,))
    return db.execute("select used, paid from u where id=?", (uid,)).fetchone()


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("🩺 ShifoAI ni ochish", web_app=WebAppInfo(WEBAPP))]])
    await update.message.reply_text(
        "Assalomu alaykum! Shifokor yozuvini (matn) yuboring, men bemor uchun xulosa tayyorlayman.\n"
        f"Premium {FREE} marta bepul.",
        reply_markup=kb,
    )


async def transcribe(voice_bytes: bytes) -> str:
    # TODO: ovozni matnga o'giradigan xizmatni shu yerga ulang (o'zbek tilini qo'llab-quvvatlaydigan).
    raise NotImplementedError


def summarize(text: str) -> str:
    r = ai.messages.create(model=MODEL, max_tokens=1000, system=SYSTEM,
                           messages=[{"role": "user", "content": text}])
    return r.content[0].text


async def note(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    m = update.message
    uid = update.effective_user.id
    used, paid = stats(uid)
    if not paid and used >= FREE:
        await m.reply_text(f"Bepul {FREE} marta tugadi. Davom etish uchun obunani Click orqali to'lang.")
        return
    text = m.text
    if m.voice:
        try:
            f = await (await m.voice.get_file()).download_as_bytearray()
            text = await transcribe(bytes(f))
        except NotImplementedError:
            await m.reply_text("Ovozni matnga o'girish hali ulanmagan. Hozircha matn yuboring.")
            return
    try:
        out = await asyncio.to_thread(summarize, text)
    except Exception:
        await m.reply_text("Xatolik yuz berdi, birozdan keyin qayta urinib ko'ring. Bepul urinish sarflanmadi.")
        return
    db.execute("update u set used=used+1 where id=?", (uid,))
    db.commit()
    left = "" if paid else f"\n\nBepul qoldi: {max(0, FREE - used - 1)}"
    await m.reply_text(out + left)


async def post_init(app: Application):
    await app.bot.set_chat_menu_button(menu_button=MenuButtonWebApp("ShifoAI", WebAppInfo(WEBAPP)))


def main():
    app = Application.builder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler((filters.TEXT & ~filters.COMMAND) | filters.VOICE, note))
    app.run_polling()


if __name__ == "__main__":
    main()
