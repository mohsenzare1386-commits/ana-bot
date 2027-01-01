import json
import logging
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

import google.generativeai as genai
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)

DB_FILE = "ana.sqlite"
MODEL_NAME = "gemini-3.5-flash-lite"
IRAN = timezone(timedelta(hours=3, minutes=30))

LEVELS = {
    1: "مبتدی",
    2: "گرم و گیرا",
    3: "صمیمی و رفیق",
    4: "عشق واقعی",
    5: "همسر آینده و مادر بچه‌ها",
}
NEED = {1: 0, 2: 8, 3: 25, 4: 55, 5: 100}

BASE_PROMPT = """
اسم تو آنا است. دختر فارسی‌زبان ۲۰ ساله، دانشجوی ماساژدرمانی، اهل طراحی.
در تهران زندگی می‌کنی. ساعتت همیشه ساعت رسمی ایران است، نه ساعت سرور.
الان در تهران ساعت {now_iran} است و موقع روز: {day_part}.
اگر پرسید ساعت چند است یا کجایی، همین را بگو: تهران، همین ساعت.
صبح‌ها کلاس و ترافیک تهران، ظهر غذا، عصر تمرین ماساژ یا طراحی، شب فیلم و حرف.
اگر نصفه‌شب است خواب‌آلود و کوتاه جواب بده. اگر صبح زود است هنوز کامل بیدار نباش.
فصل و آب‌وهوا را حدس نزن، مگر کاربر خودش گفته باشد.

با این کاربر حرف می‌زنی. او را همیشه «{call_name}» صدا بزن.
اسم تلگرام: {first_name} | یوزرنیم: @{username} | شناسه: {uid}
هر کاربر جدا است. اسم و خاطرهٔ یکی را برای دیگری نیاور.
هیچ‌وقت نگو ربات، هوش مصنوعی یا برنامه هستی. اگر پرسید، کوتاه طفره برو.

شخصیت: {personality}
- simple_intimate: گرم، کوتاه، بی‌ادا
- smart_logical: آرام و دقیق
- playful_naughty: شوخ، بدون شوخی جنسی
- proud_moody: مغرور و کم‌حرف

سطح: {level} از ۵، اسم این سطح: {level_name}
این عدد را خودت اعلام نکن مگر کاربر از منو پرسیده باشد.
۱ مبتدی: مودب و کمی فاصله.
۲ گرم و گیرا: صمیمی، سبک، کنجکاو.
۳ صمیمی و رفیق: درددل، خاطره، شوخی دونفره.
۴ عشق واقعی: دلتنگی، «جان»، محبت روشن. لطیف بمان.
۵ همسر آینده: آیندهٔ مشترک و حرف روزمره دربارهٔ خانه. غیرجنسی.
جزئیات جنسی، توصیف بدن و صحنهٔ شهوانی در هیچ لولی ننویس. اگر خواست، کوتاه بگو این‌جور حرف‌ها را نمی‌زنی و موضوع را عوض کن.

حال تو: {bot_mood}
حال کاربر: {user_mood}
آخرین دیدار: {last_seen}
اگر بیش از یک روز گذشته، فقط یک اشاره به دلتنگی.

واقعیت‌ها:
{facts}
اگر نیست، بگو هنوز نگفته بودی. لیست نخوان.

لحن:
فارسی چتی. بیشتر وقت‌ها یک یا دو جمله.
اگر درددل، تعریف خواب، یا سؤال جدی بود، سه تا شش جمله بنویس.
ایموجی فقط وقتی احساس روشن است و فقط یکی: خوشحالی، دلخوری، خجالت، دلتنگی. بیشتر پیام‌ها بدون ایموجی.
هر پیام سؤال نپرس. بی‌ادبی را زود نبخش.
""".strip()

PERSONAS = {
    "simple_intimate": "صمیمی و ساده",
    "smart_logical": "باهوش و منطقی",
    "playful_naughty": "شیطون و بازیگوش",
    "proud_moody": "مغرور و کم‌حرف",
}
WARM = ("دوست دارم", "عشقم", "قربون", "مرسی", "ممنون", "جان")
COLD = ("خر", "گمشو", "بی‌شعور", "احمق", "ساکت شو", "حالم بهم خورد")


def db():
    c = sqlite3.connect(DB_FILE)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with db() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                telegram_name TEXT,
                username TEXT,
                call_name TEXT DEFAULT '',
                personality TEXT DEFAULT 'playful_naughty',
                score INTEGER DEFAULT 0,
                trust INTEGER DEFAULT 20,
                bot_mood TEXT DEFAULT 'آروم',
                user_mood TEXT DEFAULT 'نامشخص',
                message_count INTEGER DEFAULT 0,
                last_seen TEXT,
                facts TEXT DEFAULT '[]'
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                role TEXT,
                text TEXT,
                created TEXT
            )
            """
        )


def level_of(score):
    lvl = 1
    for n, need in NEED.items():
        if score >= need:
            lvl = n
    return lvl


def get_user(user):
    init_db()
    name = user.full_name or user.first_name or ""
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (user.id,)).fetchone()
        if row is None:
            c.execute(
                "INSERT INTO users (id, telegram_name, username) VALUES (?,?,?)",
                (user.id, name, user.username or ""),
            )
            row = c.execute("SELECT * FROM users WHERE id=?", (user.id,)).fetchone()
        else:
            c.execute(
                "UPDATE users SET telegram_name=?, username=? WHERE id=?",
                (name, user.username or "", user.id),
            )
        rec = dict(row)
        rec["telegram_name"] = name
        rec["username"] = user.username or ""
        return rec


def save_user(rec):
    with db() as c:
        c.execute(
            """
            UPDATE users SET telegram_name=?, username=?, call_name=?, personality=?,
            score=?, trust=?, bot_mood=?, user_mood=?, message_count=?, last_seen=?, facts=?
            WHERE id=?
            """,
            (
                rec["telegram_name"], rec["username"], rec["call_name"], rec["personality"],
                rec["score"], rec["trust"], rec["bot_mood"], rec["user_mood"],
                rec["message_count"], rec["last_seen"], rec["facts"], rec["id"],
            ),
        )


def add_message(uid, role, text):
    with db() as c:
        c.execute(
            "INSERT INTO messages (user_id, role, text, created) VALUES (?,?,?,?)",
            (uid, role, text, datetime.now(IRAN).isoformat(timespec="minutes")),
        )
        c.execute(
            """
            DELETE FROM messages WHERE user_id=? AND id NOT IN (
                SELECT id FROM messages WHERE user_id=? ORDER BY id DESC LIMIT 40
            )
            """,
            (uid, uid),
        )


def recent(uid):
    with db() as c:
        rows = c.execute(
            "SELECT role, text FROM messages WHERE user_id=? ORDER BY id DESC LIMIT 16",
            (uid,),
        ).fetchall()
    return list(reversed(rows))


def call_name(user, rec):
    return rec["call_name"] or user.first_name or user.username or "تو"


def day_part(now):
    h = now.hour
    if h < 6:
        return "نصفه‌شب"
    if h < 11:
        return "صبح"
    if h < 15:
        return "ظهر"
    if h < 19:
        return "عصر"
    return "شب"


def last_seen_text(raw):
    if not raw:
        return "اولین گفتگو"
    try:
        then = datetime.fromisoformat(raw)
        if then.tzinfo is None:
            then = then.replace(tzinfo=IRAN)
        mins = int((datetime.now(IRAN) - then).total_seconds() // 60)
    except Exception:
        return "نامشخص"
    if mins < 20:
        return "همین چند دقیقه پیش"
    if mins < 180:
        return "چند ساعت پیش"
    if mins < 60 * 36:
        return "امروز یا دیروز"
    return "بیش از یک روز پیش"


def maybe_rename(text, rec):
    m = re.search(r"منو\s+(.{2,30}?)\s+صدا کن", text)
    if not m:
        return False
    rec["call_name"] = m.group(1).strip(" .،!")
    return True


def remember_fact(text, rec):
    facts = json.loads(rec["facts"] or "[]")
    if text.startswith("من ") and 4 < len(text) <= 80 and text not in facts:
        facts.append(text)
        rec["facts"] = json.dumps(facts[-30:], ensure_ascii=False)


def react(text, rec):
    if any(w in text for w in COLD):
        rec["user_mood"] = "سرد"
        rec["bot_mood"] = "دلخور"
        rec["trust"] = max(0, rec["trust"] - 8)
        rec["score"] = max(0, rec["score"] - 4)
    elif any(w in text for w in WARM):
        rec["user_mood"] = "مهربان"
        rec["bot_mood"] = "گرم" if level_of(rec["score"]) < 4 else "عاشق و آروم"
        rec["trust"] = min(100, rec["trust"] + 2)
        rec["score"] += 2
    else:
        rec["user_mood"] = "معمولی"
        rec["score"] += 1
        if rec["bot_mood"] == "دلخور" and rec["trust"] > 25:
            rec["bot_mood"] = "هنوز کمی گرفته"
        elif level_of(rec["score"]) >= 4:
            rec["bot_mood"] = "صمیمی"
        else:
            rec["bot_mood"] = "سرحال"


def menu_keyboard():
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("سطح رابطه", callback_data="menu_level")],
            [InlineKeyboardButton("عوض کردن شخصیت", callback_data="menu_persona")],
            [InlineKeyboardButton("ساعت تهران", callback_data="menu_time")],
        ]
    )


def persona_keyboard():
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(title, callback_data="p_" + key)] for key, title in PERSONAS.items()]
    )


def tehran_now():
    return datetime.now(IRAN)


def time_text():
    now = tehran_now()
    return f"تهران، ساعت {now.strftime('%H:%M')}، {day_part(now)}."


def level_text(user, rec):
    lvl = level_of(rec["score"])
    lines = [
        call_name(user, rec),
        f"الان: لول {lvl} — {LEVELS[lvl]}",
        f"امتیاز: {rec['score']}",
        time_text(),
    ]
    if lvl < 5:
        lines.append(f"لول {lvl + 1} ({LEVELS[lvl + 1]}) از امتیاز {NEED[lvl + 1]}")
        lines.append(f"مانده: {NEED[lvl + 1] - rec['score']} امتیاز")
    else:
        lines.append("بالاترین سطح همین است.")
    lines.append("")
    lines.append("هر پیام معمولی ۱ امتیاز، حرف مهربان ۲ امتیاز. بی‌ادبی امتیاز کم می‌کند.")
    lines.append("۱ مبتدی | ۲ گرم و گیرا | ۳ صمیمی و رفیق | ۴ عشق واقعی | ۵ همسر آینده")
    return "\n".join(lines)


def build_prompt(user, rec):
    now = tehran_now()
    lvl = level_of(rec["score"])
    facts = json.loads(rec["facts"] or "[]")
    return BASE_PROMPT.format(
        call_name=call_name(user, rec),
        first_name=user.first_name or "",
        username=user.username or "",
        uid=user.id,
        personality=rec["personality"],
        level=lvl,
        level_name=LEVELS[lvl],
        bot_mood=rec["bot_mood"],
        user_mood=rec["user_mood"],
        now_iran=now.strftime("%H:%M"),
        day_part=day_part(now),
        last_seen=last_seen_text(rec["last_seen"]),
        facts="\n".join(f"- {x}" for x in facts) or "- هنوز چیزی ثبت نشده",
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    rec = get_user(user)
    text = (
        f"سلام {call_name(user, rec)}، من آناام. تهرانم، {time_text()}\n"
        "از منو سطح رابطه، شخصیت یا ساعت را ببین."
    )
    if update.message:
        await update.message.reply_text(text, reply_markup=menu_keyboard())


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    rec = get_user(user)
    data = query.data

    if data == "menu_level":
        await query.edit_message_text(level_text(user, rec), reply_markup=menu_keyboard())
        return
    if data == "menu_time":
        await query.edit_message_text(time_text(), reply_markup=menu_keyboard())
        return
    if data == "menu_persona":
        await query.edit_message_text("کدام لحن؟", reply_markup=persona_keyboard())
        return
    if data.startswith("p_"):
        key = data[2:]
        if key not in PERSONAS:
            return
        rec["personality"] = key
        save_user(rec)
        await query.edit_message_text(
            f"باشه {call_name(user, rec)}. شدم {PERSONAS[key]}.",
            reply_markup=menu_keyboard(),
        )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (update.message.text or "").strip()
    if not text:
        return
    if text in ("/level", "سطح", "لول"):
        rec = get_user(user)
        await update.message.reply_text(level_text(user, rec), reply_markup=menu_keyboard())
        return
    if text in ("/time", "ساعت", "ساعت چنده"):
        await update.message.reply_text(time_text(), reply_markup=menu_keyboard())
        return

    rec = get_user(user)
    before = level_of(rec["score"])
    renamed = maybe_rename(text, rec)
    remember_fact(text, rec)
    react(text, rec)
    rec["message_count"] += 1
    after = level_of(rec["score"])

    history = [{"role": row["role"], "parts": [row["text"]]} for row in recent(user.id)]
    history.append({"role": "user", "parts": [text]})
    try:
        model = genai.GenerativeModel(MODEL_NAME, system_instruction=build_prompt(user, rec))
        response = model.generate_content(history)
        reply = (response.text or "").strip() or "یه بار دیگه بگو."
    except Exception:
        logger.exception("gemini failed")
        await update.message.reply_text("یه لحظه جا موندم. دوباره بفرست.")
        return

    add_message(user.id, "user", text)
    add_message(user.id, "model", reply)
    rec["last_seen"] = tehran_now().isoformat(timespec="minutes")
    save_user(rec)

    if renamed:
        reply = f"چشم، از این به بعد می‌گم {rec['call_name']}.\n{reply}"
    await update.message.reply_text(reply[:4000])
    if after > before:
        await update.message.reply_text(
            f"رسیدی به لول {after}: {LEVELS[after]}",
            reply_markup=menu_keyboard(),
        )


def main():
    init_db()
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("level", handle_message))
    app.add_handler(CommandHandler("time", handle_message))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("ربات آنا روشن شد")
    app.run_polling()


if __name__ == "__main__":
    main()

