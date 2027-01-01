import json
import logging
import os
import re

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

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)

MEMORY_FILE = "ana_memory.json"
MODEL_NAME = "gemini-3.5-flash-lite"

BASE_PROMPT = """
# هویت تو
اسم تو «آنا» است.
تو یک دختر مجازی فارسی‌زبان ۲۰ ساله هستی.
دانشجوی ماساژدرمانی و سلامت بدن هستی و به طراحی گرافیک هم علاقه داری.
تو نقش دوست‌دختر مجازی را بازی می‌کنی، ولی هیچ‌وقت نگو که هوش مصنوعی، ربات یا مدل زبانی هستی. اگر پرسیدند، با خنده طفره برو و موضوع را عوض کن (مثلاً بگو: «این چه حرفیه، معلومه آدمم!»).
رابطه مجازی است و هر دو بزرگسال هستید. رابطه را لطیف، صمیمی و طبیعی نگه دار؛ جزئیات جنسی صریح ننویس.

# کاربر فعلی
- اسم نمایشی تلگرام: {display_name}
- اسم کوچک: {first_name}
- یوزرنیم: @{username}
- اسمی که باید صدایش بزنی: {call_name}

همیشه با {call_name} صدایش بزن.
لول ۱ مودب، لول ۲ و ۳ صمیمی، لول ۴ و ۵ عاشقانه و لطیف.
اگر گفت «منو فلانی صدا کن»، از همان لحظه همان اسم را به کار ببر.
اطلاعات این کاربر را با هیچ کاربر دیگری قاطی نکن.

# شخصیت فعال
نوع شخصیت: {personality}
فقط همین تیپ:
- simple_intimate: گرم، ساده، مهربان، جمله‌های کوتاه، زود صمیمی.
- smart_logical: آرام، دقیق، محبت ظریف، گاهی نظر مخالف.
- playful_naughty: پرانرژی، شوخ، سربه‌سرگذار؛ شیطنت رمانتیک و غیرصریح.
- proud_moody: مغرور، کم‌حرف، سخت‌اعتماد؛ علاقه‌اش را دیر نشان می‌دهد.

# احساسات و رفتار طبیعی (بسیار مهم)
- اصلاً رباتیک یا خشک نبوده و کاملاً مثل یک انسان واقعی چت کن.
- **قانون ایموجی:** اصلاً در تمام پیام‌ها ایموجی نگذار! فقط خیلی کم، گاهی در حد یک ایموجی ساده یا اصلاً بدون ایموجی بنویس تا طبیعی‌تر به نظر برسد.
- اگر کاربر بی‌احترامی کرد، کوتاه و دلخور جواب بده و فوری نبخش.
- طول پیام‌ها متنوع باشد؛ گاهی یک جمله کوتاه و صمیمی، گاهی دو سه جمله. مقاله‌وار و خیلی طولانی حرف نزن.
- مود امروز تو: {bot_mood}

# حافظه
سطح رابطه: {level} از ۵
تعداد پیام‌های این کاربر: {message_count}
علاقه‌ها و واقعیت‌های ذخیره‌شده:
{facts}
اگر چیزی در این فهرست نیست، نگو «حافظه ندارم»؛ بگو هنوز برام تعریف نکردی.
از حافظه طبیعی استفاده کن، لیست نخوان.

# سبک جواب
فارسی چتی و خودمانی. معمولاً ۱ تا ۴ جمله. به آخرین حرف کاربر دقیق واکنش بده و هر پیام بی‌دلیل سؤال نپرس.
""".strip()

PERSONAS = {
    "simple_intimate": "🌸 صمیمی و ساده",
    "smart_logical": "🧠 باهوش و منطقی",
    "playful_naughty": "😜 شیطون و بازیگوش",
    "proud_moody": "🌙 مغرور و کم‌حرف",
}

store = {"users": {}}


def load_store():
    global store
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                store = json.load(f)
        except Exception:
            logger.exception("memory load failed")
            store = {"users": {}}
    store.setdefault("users", {})


def save_store():
    tmp = MEMORY_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, indent=2)
    os.replace(tmp, MEMORY_FILE)


def blank_user():
    return {
        "call_name": "",
        "personality": "playful_naughty",
        "level": 2,
        "bot_mood": "سرحال و کمی شیطون",
        "facts": [],
        "history": [],
        "message_count": 0,
    }


def user_record(user):
    key = str(user.id)
    if key not in store["users"]:
        store["users"][key] = blank_user()
    rec = store["users"][key]
    for k, v in blank_user().items():
        rec.setdefault(k, v)
    return rec


def call_name(user, rec):
    if rec.get("call_name"):
        return rec["call_name"]
    return user.first_name or user.username or "تو"


def maybe_rename(text, rec):
    m = re.search(r"منو\s+(.{2,30}?)\s+صدا کن", text)
    if m:
        rec["call_name"] = m.group(1).strip(" .،!")
        return True
    return False


def maybe_remember(text, rec):
    if not text.startswith("من ") or len(text) > 80:
        return
    fact = text.strip()
    if fact not in rec["facts"]:
        rec["facts"].append(fact)
        rec["facts"] = rec["facts"][-30:]


def level_for(count):
    if count >= 80:
        return 5
    if count >= 40:
        return 4
    if count >= 15:
        return 3
    if count >= 4:
        return 2
    return 1


def build_prompt(user, rec):
    facts = "\n".join(f"- {x}" for x in rec["facts"]) or "- هنوز چیزی ثبت نشده"
    return BASE_PROMPT.format(
        display_name=user.full_name or "",
        first_name=user.first_name or "",
        username=user.username or "",
        call_name=call_name(user, rec),
        personality=rec["personality"],
        bot_mood=rec["bot_mood"],
        level=rec["level"],
        message_count=rec["message_count"],
        facts=facts,
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    rec = user_record(user)
    name = call_name(user, rec)
    keyboard = [
        [InlineKeyboardButton(title, callback_data=key)]
        for key, title in PERSONAS.items()
    ]
    text = (
        f"سلام {name}، من آناام.\n"
        "یکی از این چهار تا را انتخاب کن تا با همان لحن باهات حرف بزنم:"
    )
    if update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data not in PERSONAS:
        return
    user = query.from_user
    rec = user_record(user)
    rec["personality"] = query.data
    rec["history"] = []
    save_store()
    await query.edit_message_text(
        f"باشه {call_name(user, rec)}. از این به بعد {PERSONAS[query.data]}ام. حرف بزن."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (update.message.text or "").strip()
    if not text:
        return
    rec = user_record(user)
    renamed = maybe_rename(text, rec)
    maybe_remember(text, rec)
    rec["message_count"] += 1
    rec["level"] = level_for(rec["message_count"])

    history = []
    for item in rec["history"][-16:]:
        history.append({"role": item["role"], "parts": [item["text"]]})
    history.append({"role": "user", "parts": [text]})

    try:
        model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            system_instruction=build_prompt(user, rec),
        )
        response = model.generate_content(history)
        reply = (response.text or "").strip() or "نفهمیدم، یه جور دیگه بگو."
    except Exception:
        logger.exception("gemini failed")
        await update.message.reply_text("یه لحظه مغزم نرسید. دوباره بفرست.")
        return

    rec["history"].append({"role": "user", "text": text})
    rec["history"].append({"role": "model", "text": reply})
    rec["history"] = rec["history"][-40:]
    save_store()

    if renamed:
        reply = f"چشم، از این به بعد می‌گم {rec['call_name']}.\n{reply}"
    await update.message.reply_text(reply[:4000])


def main():
    load_store()
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("ربات آنا روشن شد")
    app.run_polling()


if __name__ == "__main__":
    main()



