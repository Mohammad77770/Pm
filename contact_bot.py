# -*- coding: utf-8 -*-
"""ربات پیام‌رسان (غیرناشناس). متغیرها: BOT_TOKEN و OWNER_ID"""
import os, json, html
from telegram import Update, InlineKeyboardButton as Btn, InlineKeyboardMarkup
from telegram.error import TelegramError
from telegram.ext import (ApplicationBuilder, CommandHandler, MessageHandler,
                          CallbackQueryHandler, filters)

TOKEN = os.environ["BOT_TOKEN"]
OWNER = int(os.environ["OWNER_ID"])
DB = os.path.join("/data" if os.path.isdir("/data") else ".", "contact.json")
# این متن همیشه به فرستنده نشون داده می‌شه
NOTICE = ("ℹ️ این پیام‌رسان ناشناس نیست: اسم، یوزرنیم و آیدی عددی شما "
          "همراه پیام برای صاحب ربات ارسال می‌شه.")

db = {"welcome": "👋 سلام! پیامت رو بفرست.", "sent": "✅ پیامت رسید.",
      "agreed": [], "blocked": [], "map": {}}
if os.path.exists(DB):
    with open(DB, encoding="utf-8") as f:
        db.update(json.load(f))


def save():
    with open(DB, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False)


async def ask_consent(msg):
    kb = InlineKeyboardMarkup([[Btn("✅ قبول دارم", callback_data="agree")]])
    await msg.reply_text(f"{db['welcome']}\n\n{NOTICE}", reply_markup=kb)


async def start(u, c):
    if u.effective_user.id == OWNER:
        return await u.message.reply_text(
            "برای جواب دادن، روی پیام کاربر Reply کن.\n"
            "/setwelcome متن\n/setsent متن\n"
            "/block و /unblock (با Reply روی پیام کاربر)")
    await ask_consent(u.message)


async def agree(u, c):
    q = u.callback_query
    if q.from_user.id not in db["agreed"]:
        db["agreed"].append(q.from_user.id)
        save()
    await q.answer()
    await q.edit_message_text(f"{NOTICE}\n\nحالا پیامت رو بفرست.")


async def set_text(u, c):
    cmd, _, text = u.message.text.partition(" ")
    if not text.strip():
        return await u.message.reply_text("متن رو بعد از دستور بنویس.")
    db["welcome" if cmd.startswith("/setwelcome") else "sent"] = text.strip()
    save()
    await u.message.reply_text("✅ ذخیره شد.")


def target(msg):
    r = msg.reply_to_message
    return db["map"].get(str(r.message_id)) if r else None


async def block(u, c):
    uid = target(u.message)
    if not uid:
        return await u.message.reply_text("روی پیام کاربر Reply کن.")
    blocked = set(db["blocked"])
    if u.message.text.startswith("/unblock"):
        blocked.discard(uid)
    else:
        blocked.add(uid)
    db["blocked"] = list(blocked)
    save()
    await u.message.reply_text("✅ انجام شد.")


async def relay(u, c):
    msg, user = u.message, u.effective_user
    if user.id == OWNER:
        uid = target(msg)
        if not uid:
            return await msg.reply_text("برای جواب، روی پیام کاربر Reply کن.")
        try:
            await msg.copy(uid)
        except TelegramError as e:
            return await msg.reply_text(f"❌ ارسال نشد: {e}")
        return await msg.reply_text("✅ فرستاده شد.")
    if user.id in db["blocked"]:
        return
    if user.id not in db["agreed"]:
        return await ask_consent(msg)
    info = (f"👤 {html.escape(user.full_name)}\n"
            f"🔗 {'@' + user.username if user.username else 'بدون یوزرنیم'}\n"
            f"🆔 <code>{user.id}</code>")
    head = await c.bot.send_message(OWNER, info, parse_mode="HTML")
    copy = await msg.copy(OWNER)
    db["map"][str(head.message_id)] = db["map"][str(copy.message_id)] = user.id
    save()
    await msg.reply_text(db["sent"])


def main():
    app = ApplicationBuilder().token(TOKEN).build()
    owner = filters.User(OWNER)
    private = filters.ChatType.PRIVATE
    app.add_handler(CommandHandler("start", start, filters=private))
    app.add_handler(CommandHandler(["setwelcome", "setsent"], set_text, filters=owner & private))
    app.add_handler(CommandHandler(["block", "unblock"], block, filters=owner & private))
    app.add_handler(CallbackQueryHandler(agree, pattern="^agree$"))
    app.add_handler(MessageHandler(private & ~filters.COMMAND & ~filters.UpdateType.EDITED, relay))
    app.run_polling()


if __name__ == "__main__":
    main()
      
