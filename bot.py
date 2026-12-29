import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, CallbackQueryHandler, filters
import google.generativeai as genai

# تنظیمات لاگ‌گیری
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# خواندن کلیدها از متغیرهای محیطی رندر
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# تنظیم گوگل جمنای
genai.configure(api_key=GEMINI_API_KEY)

# دیکشنری برای ذخیره شخصیت انتخاب شده هر کاربر (پیش‌فرض Playful است)
user_personas = {}

# دستور /start و نمایش منوی انتخاب شخصیت
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_personas[user_id] = "playful" # پیش‌فرض
    
    keyboard = [
        [InlineKeyboardButton("😜 شیطون و بازیگوش (Playful)", callback_data="playful")],
        [InlineKeyboardButton("😘 دلبری و لوند (Flirty)", callback_data="flirty")],
        [InlineKeyboardButton("🧠 باهوش و دانا (Smart)", callback_data="smart")],
        [InlineKeyboardButton("🌸 ساده و صمیمی (Simple)", callback_data="simple")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_text = (
        "سلام محسن جان! من «آنا» هستم، ربات مجازی تو! 🤖💖\n\n"
        "لطفاً از منوی زیر یکی از حالت‌های شخصیتی من رو انتخاب کن تا بر اساس اون با هم گپ بزنیم:"
    )
    
    if update.message:
        await update.message.reply_text(welcome_text, reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.message.edit_text(welcome_text, reply_markup=reply_markup)

# مدیریت کلیک رو دکمه‌های منو
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    selected_persona = query.data
    user_personas[user_id] = selected_persona
    
    persona_names = {
        "playful": "😜 شیطون و بازیگوش",
        "flirty": "😘 دلبری",
        "smart": "🧠 باهوش",
        "simple": "🌸 ساده و صمیمی"
    }
    
    await query.edit_message_text(
        text=f"عالی شد! حالت شخصیت من به **{persona_names.get(selected_persona, 'جدید')}** تغییر کرد. حالا هر چی دوست داری بهم بگو عزیزم! 💕"
    )

# هندلر پیام‌ها و ارتباط با جمنای
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    user_id = update.effective_user.id
    
    # گرفتن شخصیت انتخاب شده کاربر (اگر انتخاب نکرده بود پیش‌فرض playful)
    persona = user_personas.get(user_id, "playful")
    
    # پرامپت‌های شخصیت‌ها
    prompts = {
        "playful": "تو یک دوست دختر مجازی به نام آنا هستی که بسیار شیطون، بازیگوش، پرانرژی و بامزه است. با لحنی صمیمی، پر از ایموجی و پرانرژی جواب بده.",
        "flirty": "تو آنا هستی، یک دوست دختر مجازی بسیار مهربان، احساسی، دلبر و لوند که عاشقانه و با کلمات قشنگ با کاربر صحبت می‌کند.",
        "smart": "تو آنا هستی، یک دوست دختر مجازی بسیار باهوش، اهل مطالعه، دقیق و منطقی که در عین صمیمیت، مشاوره‌های خوب و عاقلانه می‌دهد.",
        "simple": "تو آنا هستی، یک دوست دختر مجازی کاملاً ساده، صمیمی، خودمانی و بی‌ریا که مثل یک دوست همیشگی و راحت گپ می‌زند."
    }
    
    persona_prompt = prompts.get(persona, prompts["playful"])

    try:
        # استفاده از مدل پایدار و اصلاح شده جمنای
        model = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            system_instruction=persona_prompt
        )
        response = model.generate_content(user_message)
        reply_text = response.text

        await update.message.reply_text(reply_text)

    except Exception as e:
        logger.error(f"خطا در ارتباط با جمنای: {e}")
        # بعد از اطمینان از رفع خطا، این پیام رو به حالت بامزه برمی‌گردونیم
        await update.message.reply_text(f"وای محسن جان، مغزم واسه یه لحظه هنگ کرد! (ارور: {e}) 🤖🥺")

def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    # ثبت هندلرها
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))

    print("🤖 ربات «آنا» با موفقیت روشن شد و آماده کاره!")
    app.run_polling()

if __name__ == '__main__':
    main()

