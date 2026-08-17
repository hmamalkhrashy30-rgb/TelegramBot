import os
import yt_dlp
from flask import Flask, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# ====== الإعدادات الأساسية (تُقرأ من بيئة ريندر) ======
TOKEN = os.environ.get("BOT_TOKEN")  # ضع التوكن الجديد هنا في ريندر فقط
URL = os.environ.get("RENDER_URL", "https://your-app.onrender.com")  # رابط التطبيق

# ====== قائمة القنوات المطلوب الاشتراك فيها ======
REQUIRED_CHANNELS = ["@BM_W907", "@iiiivib", "@NIO_Ol"]

app = Flask(__name__)
telegram_app = Application.builder().token(TOKEN).build()

# ====== دالة التحقق من الاشتراك في جميع القنوات ======
async def check_subscription(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    for channel in REQUIRED_CHANNELS:
        try:
            member = await context.bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status not in ["member", "administrator", "creator"]:
                return False
        except Exception:
            return False
    return True

# ====== دالة التحميل ======
async def download_video(url: str):
    # إنشاء مجلد التحميلات إذا لم يكن موجوداً
    os.makedirs("downloads", exist_ok=True)
    ydl_opts = {
        'format': 'best[height<=720]',  # جودة 720p لتجنب تجاوز حد 50 ميجا
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'quiet': True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return ydl.prepare_filename(info)

# ====== أمر /start ======
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not await check_subscription(user_id, context):
        # بناء أزرار الاشتراك
        keyboard = []
        for ch in REQUIRED_CHANNELS:
            keyboard.append([InlineKeyboardButton(f"📢 اشترك في {ch}", url=f"https://t.me/{ch[1:]}")])
        await update.message.reply_text(
            "⚠️ **للأسف، أنت غير مشترك في القنوات المطلوبة!**\n\nيرجى الاشتراك في القنوات التالية ثم اضغط /start مرة أخرى:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        return
    await update.message.reply_text("👋 أهلاً بك! أرسل لي رابط فيديو (يوتيوب، تيك توك، إنستا، إلخ) وسأحمله لك فوراً.")

# ====== معالجة الرسائل (الروابط) ======
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    # التحقق من الاشتراك أولاً
    if not await check_subscription(user_id, context):
        keyboard = []
        for ch in REQUIRED_CHANNELS:
            keyboard.append([InlineKeyboardButton(f"📢 اشترك في {ch}", url=f"https://t.me/{ch[1:]}")])
        await update.message.reply_text(
            "⚠️ **يجب الاشتراك في القنوات أولاً!**",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        return

    msg = update.message
    url = msg.text.strip()
    
    if not (url.startswith("http://") or url.startswith("https://")):
        await msg.reply_text("❌ هذا ليس رابطاً صحيحاً! أرسل رابط يبدأ بـ http")
        return

    await msg.reply_text("⏳ جاري تحميل الفيديو... انتظر قليلاً (قد يأخذ دقيقة).")
    
    try:
        file_path = await download_video(url)
        # التأكد من أن الملف ليس أكبر من 50 ميجا (حد تليجرام)
        if os.path.getsize(file_path) > 50 * 1024 * 1024:
            await msg.reply_text("⚠️ الفيديو أكبر من 50 ميجا! جرب رابط فيديو آخر أقل جودة.")
            os.remove(file_path)
            return
            
        await msg.reply_video(video=open(file_path, 'rb'), supports_streaming=True)
        os.remove(file_path)  # حذف الملف لتوفير المساحة
    except Exception as e:
        await msg.reply_text(f"❌ فشل التحميل: {str(e)[:150]}")

# ====== إعداد Webhook لتلقي التحديثات ======
@app.route(f"/{TOKEN}", methods=["POST"])
async def webhook():
    data = request.get_json(force=True)
    update = Update.de_json(data, telegram_app.bot)
    await telegram_app.process_update(update)
    return "ok", 200

@app.route("/")
def home():
    return "✅ Bot is running and ready!"

# ====== تشغيل الخادم ======
if __name__ == "__main__":
    # تعيين الويب هوك تلقائياً عند بدء التشغيل
    with telegram_app:
        telegram_app.bot.set_webhook(url=f"{URL}/{TOKEN}")
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
