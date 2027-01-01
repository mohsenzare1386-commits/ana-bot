import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, CallbackQueryHandler, filters
import google.generativeai as genai

# تنظیمات لاگ‌گیری برای رصد ربات
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# خواندن توکن‌ها از متغیرهای محیطی Render
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# تنظیم کلید API گوگل جمنای
genai.configure(api_key=GEMINI_API_KEY)

# ذخیره شخصیت انتخابی هر کاربر (پیش‌فرض: شیطون)
user_personas = {}

# دستور /start که همون اول کار منو رو باز میکنه
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_personas[user_id] = "playful" # حالت پیش‌فرض اولیه
    
    keyboard = [
        [InlineKeyboardButton("😜 شیطون و بازیگوش (Playful)", callback_data="playful")],
        [InlineKeyboardButton("😘 دلبری و لوند (Flirty)", callback_data="flirty")],
        [InlineKeyboardButton("🧠 باهوش و دانا (Smart)", callback_data="smart")],
        [InlineKeyboardButton("🌸 ساده و صمیمی (Simple)", callback_data="simple")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_text = (
        "سلام محسن جان! من «آنا» هستم، ربات مجازی تو! 🤖💖\n\n"
        "به دنیای خودمون خوش اومدی! اول از همه، از منوی زیر یکی از حالت‌های شخصیتی من رو انتخاب کن تا بر همون اساس باهات حرف بزنم:"
    )
    
    if update.message:
        await update.message.reply_text(welcome_text, reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.message.edit_text(welcome_text, reply_markup=reply_markup)

# مدیریت انتخاب دکمه‌ها توسط کاربر
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    selected_persona = query.data
    user_personas[user_id] = selected_persona
    
    persona_names = {
        "playful": "😜 شیطون و بازیگوش",
        "flirty": "😘 دلبری و پر از احساس",
        "smart": "🧠 باهوش و اهل منطق",
        "simple": "🌸 ساده و خودمانی"
    }
    
    await query.edit_message_text(
        text=f"عالی شد محسن جان! شخصیت من به **{persona_names.get(selected_persona, 'جدید')}** تغییر کرد. حالا هر چی دوست داری بهم بگو تا با هم گپ بزنیم! 💕"
    )

# هندلر پیام‌های متنی و ارتباط با گوگل جمنای
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    user_id = update.effective_user.id
    
    # گرفتن شخصیت انتخابی کاربر (اگر انتخاب نکرده بود همون playful در نظر گرفته میشه)
    persona = user_personas.get(user_id, "playful")
    
    prompts = {
        "playful": "تو یک دوست دختر مجازی به نام آنا هستی که بسیار شیطون، بازیگوش، پرانرژی و بامزه است. با لحنی صمیمی، پر از ایموجی و پرانرژی جواب بده.",
        "flirty": "تو آنا هستی، یک دوست دختر مجازی بسیار مهربان، احساسی، دلبر و لوند که عاشقانه، بااحساس و با کلمات قشنگ با کاربر صحبت می‌کند.",
        "smart": "تو آنا هستی، یک دوست دختر مجازی بسیار باهوش، اهل مطالعه، دقیق و منطقی که در عین صمیمیت، مشاوره‌های خوب و عاقلانه می‌دهد.",
        "simple": "تو آنا هستی، یک دوست دختر مجازی کاملاً ساده، صمیمی، خودمانی و بی‌ریا که مثل یک دوست همیشگی و راحت گپ می‌زند."
    }
    
    persona_prompt = prompts.get(persona, prompts["playful"])

    try:
        # استفاده از مدل پایدار و قدرتمند gemini-pro
        model = genai.GenerativeModel(
            model_name="gemini-3.5-flash-lite",
            system_instruction=persona_prompt
        )
        response = model.generate_content(user_message)
        reply_text = response.text

        await update.message.reply_text(reply_text)

    except Exception as e:
        logger.error(f"خطا در ارتباط با جمنای: {e}")
        await update.message.reply_text(f"وای محسن جان، مغزم واسه یه لحظه هنگ کرد! (جزئیات ارور: {e}) 🤖🥺")

def main():
    # ساخت اپلیکیشن تلگرام
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    # تعریف دستورات و هندلرها
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))

    print("🤖 ربات «آنا» با موفقیت روشن شد و آماده کاره!")
    app.run_polling()

if __name__ == '__main__':
    main()

