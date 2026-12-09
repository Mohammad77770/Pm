# -*- coding: utf-8 -*-
"""ربات پیام‌رسان (غیرناشناس). متغیرها: BOT_TOKEN و OWNER_ID"""
import os, json, html
from telegram import Update, InlineKeyboardButton as Btn, InlineKeyboardMarkup
from telegram.error import TelegramError
from telegram.ext import (ApplicationBuilder, CommandHandler, MessageHandler,
                          CallbackQueryHandler, filters)

# --- تنظیمات ---
TOKEN = os.environ["BOT_TOKEN"]
OWNER = int(os.environ["OWNER_ID"])
DB = os.path.join("/data" if os.path.isdir("/data") else ".", "contact.json")

db = {
    "welcome": "سلام!\nدکمه زیر رو بزن تا به صورت ناشناس برای <b>Mmd</b> پیام بفرستی.", 
    "sent": "✅ پیامت رسید.",
    "agreed": [], 
    "blocked": [], 
    "map": {},
    "users": {}
}

if os.path.exists(DB):
    try:
        with open(DB, encoding="utf-8") as f:
            saved_data = json.load(f)
            db.update(saved_data)
            if "users" not in db:
                db["users"] = {}
    except Exception as e:
        print("Error loading DB:", e)


def save():
    try:
        with open(DB, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False)
    except Exception as e:
        print("Error saving DB:", e)


# --- توابع اصلی ---

async def ask_consent(msg):
    kb = InlineKeyboardMarkup([[Btn("بزن بریم", callback_data="agree")]])
    await msg.reply_text(db['welcome'], reply_markup=kb, parse_mode="HTML")


async def start(u, c):
    user = u.effective_user
    
    # 👇 چک می‌کنیم که آیا این کاربر جدیده یا قبلاً استارت زده بود
    is_new = str(user.id) not in db["users"]

    # ذخیره/آپدیت کاربر در دیتابیس
    db["users"][str(user.id)] = {
        "name": user.full_name,
        "username": f"@{user.username}" if user.username else "بدون یوزرنیم"
    }
    save()

    # 👇 ارسال پیام اطلاع‌رسانی به مالک (اگر خود مالک استارت نزده باشد)
    if user.id != OWNER:
        status_text = "🆕 <b>یک کاربر جدید ربات را استارت زد!</b>" if is_new else "🔁 <b>یک کاربر قبلی دوباره استارت زد.</b>"
        info = (f"{status_text}\n\n"
                f"👤 نام: {html.escape(user.full_name)}\n"
                f"🔗 یوزرنیم: {'@' + user.username if user.username else 'ندارد'}\n"
                f"🆔 آیدی عددی: <code>{user.id}</code>")
        try:
            await c.bot.send_message(OWNER, info, parse_mode="HTML")
        except TelegramError as e:
            print("Could not notify owner:", e)

    # اگر خود مالک بود، منوی مدیریت را بفرست
    if user.id == OWNER:
        return await u.message.reply_text(
            "سلام مالک عزیز 👋\n\n"
            "دستورات مدیریتی:\n"
            "/users ← مشاهده لیست کاربران\n"
            "/send <آیدی> <متن> ← ارسال پیام مستقیم به کاربر\n"
            "/setwelcome متن ← تغییر متن خوش‌آمد\n"
            "/setsent متن ← تغییر متن تایید ارسال\n"
            "/block و /unblock (با Reply روی پیام کاربر)\n\n"
            "برای جواب دادن به پیام‌های ناشناس، روی پیام کاربر Reply کنید."
        )
    
    # اگر کاربر عادی بود، دکمه قوانین را بفرست
    await ask_consent(u.message)


async def agree(u, c):
    q = u.callback_query
    if q.from_user.id not in db["agreed"]:
        db["agreed"].append(q.from_user.id)
        save()
    await q.answer()
    await q.edit_message_text(f"{db['welcome']}\n\nحالا پیامت رو بفرست.", parse_mode="HTML")


# --- دستورات مدیریتی (فقط برای مالک) ---

async def list_users(u, c):
    if u.effective_user.id != OWNER: return
    
    if not db["users"]:
        return await u.message.reply_text("هنوز کسی ربات را استارت نکرده است.")
    
    text = "👥 <b>لیست کاربران ربات:</b>\n\n"
    for uid, info in db["users"].items():
        status = "🚫" if int(uid) in db["blocked"] else "✅"
        text += f"{status} <code>{uid}</code> | {html.escape(info['name'])} | {info['username']}\n"
    
    if len(text) > 4000:
        text = text[:4000] + "\n\n... (لیست طولانی است و بقیه نمایش داده نشد)"
        
    await u.message.reply_text(text, parse_mode="HTML")


async def send_to_user(u, c):
    if u.effective_user.id != OWNER: return
    
    parts = u.message.text.split(" ", 2)
    if len(parts) < 3:
        return await u.message.reply_text(
            "فرمت صحیح:\n<code>/send 123456789 متن پیام شما</code>", 
            parse_mode="HTML"
        )
    
    target_id = parts[1]
    msg_text = parts[2]
    
    try:
        target_id_int = int(target_id)
        if str(target_id_int) not in db["users"]:
            return await u.message.reply_text("❌ این کاربر ربات را استارت نکرده است.")
        
        await c.bot.send_message(target_id_int, msg_text)
        await u.message.reply_text(f"✅ پیام با موفقیت به {target_id_int} ارسال شد.")
    except ValueError:
        await u.message.reply_text("❌ آیدی نامعتبر است. باید عدد باشد.")
    except TelegramError as e:
        await u.message.reply_text(f"❌ ارسال نشد: {e}")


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


# --- انتقال پیام‌ها (ناشناس) ---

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
    app.add_handler(CommandHandler("users", list_users, filters=owner & private))
    app.add_handler(CommandHandler("send", send_to_user, filters=owner & private))
    app.add_handler(CommandHandler(["setwelcome", "setsent"], set_text, filters=owner & private))
    app.add_handler(CommandHandler(["block", "unblock"], block, filters=owner & private))
    app.add_handler(CallbackQueryHandler(agree, pattern="^agree$"))
    app.add_handler(MessageHandler(private & ~filters.COMMAND & ~filters.UpdateType.EDITED, relay))
    
    print("✅ ربات روشن شد...")
    app.run_polling()


if __name__ == "__main__":
    main()
