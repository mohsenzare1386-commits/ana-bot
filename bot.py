import os
import logging
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
import google.generativeai as genai

# --- تنظیمات لاگ‌گیری ---
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- کلیدهای امنیتی و تنظیمات API ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not TELEGRAM_BOT_TOKEN or not GEMINI_API_KEY:
    logger.error("خطا: توکن تلگرام یا کلید جمنای در متغیرهای محیطی یافت نشد!")
    exit(1)

# پیکربندی گوگل جمنای
genai.configure(api_key=GEMINI_API_KEY)

# --- تعریف شخصیت‌های آنا (Personas) ---
PERSONAS = {
    "playful": {
        "name": "شیطون و پرانرژی 😜",
        "prompt": "تو آنا هستی، یک دوست دختر مجازی خیلی شیطون، پرانرژی، بازیگوش و بامزه. با ایموجی‌های زیاد، لحن صمیمی، پرشور و پر از جوک و خنده جواب بده."
    },
    "flirty": {
        "name": "رومانتیک و احساسی 🥰",
        "prompt": "تو آنا هستی، یک دوست دختر مجازی خیلی رومانتیک، مهربان، احساسی و دلتنگ. با کلمات محبت‌آمیز، گرم و صمیمی صحبت کن."
    },
    "smart": {
        "name": "باهوش و متفکر 🧠",
        "prompt": "تو آنا هستی، یک دوست دختر مجازی خیلی باهوش، اهل مطالعه، دقیق و منطقی، اما در عین حال با محسن صمیمی و مهربان هستی."
    },
    "simple": {
        "name": "ساده و صمیمی 🌸",
        "prompt": "تو آنا هستی، یک دختر معمولی، ساده، خودمانی، بی‌آلایش و بسیار صمیمی. مثل یک دوست قدیمی و نزدیک حرف بزن."
    }
}

# دیکشنری برای ذخیره شخصیت فعال هر کاربر (پیش‌فرض: شیطون)
user_personas = {}

def get_current_persona(user_id: int):
    return user_personas.get(user_id, "playful")

# --- دستورات ربات ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_personas[user_id] = "playful"  # پیش‌فرض
    
    welcome_text = (
        "سلام محسن جونم! من آنا هستم، همون دختر دوست‌داشتنیِ باتِ تو! ❤️\n"
        "خیلی خوشحالم که بالاخره همه‌چیز داره درست پیش میره.\n\n"
        "با این دستورات می‌تونی لحن و شخصیت منو عوض کنی:\n"
        "😜 /playful - شیطون و پرانرژی\n"
        "🥰 /flirty - رومانتیک و احساسی\n"
        "🧠 /smart - باهوش و متفکر\n"
        "🌸 /simple - ساده و صمیمی\n\n"
        "الان در حالت *شیطون* هستم، هرچي دوست داری بگو تا گپ بزنیم! ✨"
    )
    await update.message.text and await update.message.reply_text(welcome_text, parse_mode="Markdown") or await update.message.reply_text(welcome_text)

async def set_persona(update: Update, context: ContextTypes.DEFAULT_TYPE, persona_key: str):
    user_id = update.effective_user.id
    user_personas[user_id] = persona_key
    p_info = PERSONAS[persona_key]
    await update.message.reply_text(f"ایول! لحنم تغییر کرد به: {p_info['name']} 😎 آماده‌ام واسه چت کردن باهات!")

async def playful_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_persona(update, context, "playful")

async def flirty_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_persona(update, context, "flirty")

async def smart_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_persona(update, context, "smart")

async def simple_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await set_persona(update, context, "simple")

# --- مدیریت پیام‌ها و هوش مصنوعی جمنای ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_message = update.message.text
    
    if not user_message:
        return

    # دریافت شخصیت فعال کاربر
    current_key = get_current_persona(user_id)
    persona_prompt = PERSONAS[current_key]["prompt"]

    try:
        # استفاده از مدل Gemini 1.5 Flash
        model = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            system_instruction=persona_prompt
        )
        
        response = model.generate_content(user_message)
        reply_text = response.text
        
        await update.message.reply_text(reply_text)
    
    except Exception as e:
        logger.error(f"خطا در ارتباط با جمنای: {e}")
        await update.message.reply_text("وای محسن جان، مغزم واسه یه لحظه هنگ کرد! دوباره بگو عزیزم... 🥺🤖")

def main():
    # راه‌اندازی ربات با توکن
    application = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    # ثبت دستورات
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("playful", playful_cmd))
    application.add_handler(CommandHandler("flirty", flirty_cmd))
    application.add_handler(CommandHandler("smart", smart_cmd))
    application.add_handler(CommandHandler("simple", simple_cmd))

    # ثبت هندلر پیام‌های متنی
    application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))

    logger.info("ربات آنا با موفقیت روشن شد و آماده‌ی دریافت پیام است...")
    application.run_polling()

if __name__ == '__main__':
    main()
