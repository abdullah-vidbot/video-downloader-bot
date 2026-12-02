import os, re, asyncio, tempfile, glob, logging
import yt_dlp
from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, ContextTypes, filters

logging.basicConfig(level=logging.INFO)
TOKEN = os.environ["BOT_TOKEN"]
BASE_URL = os.environ.get("RENDER_EXTERNAL_URL") or os.environ["PUBLIC_URL"]
PORT = int(os.environ.get("PORT", "10000"))
SECRET = os.environ.get("WEBHOOK_SECRET", "change-me-secret")
MAX_BYTES = 49 * 1024 * 1024  # Telegram bot upload limit is 50 MB
URL_RE = re.compile(r"https?://\S+")
lock = asyncio.Semaphore(1)  # one download at a time (free tier RAM)

def download(url, outdir):
    opts = {
        "outtmpl": f"{outdir}/%(id)s.%(ext)s",
        "format": f"best[filesize<{MAX_BYTES}][ext=mp4]/best[filesize_approx<{MAX_BYTES}]/worst[ext=mp4]/worst",
        "max_filesize": MAX_BYTES,
        "noplaylist": True,
        "quiet": True,
        "merge_output_format": "mp4",
        "socket_timeout": 30,
    }
    with yt_dlp.YoutubeDL(opts) as y:
        y.download([url])
    files = glob.glob(f"{outdir}/*")
    return files[0] if files else None

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("ابعتلي لينك فيديو من انستجرام / فيسبوك / تيك توك / X وهنزله لك. (الحد الأقصى 50 ميجا)")

async def handle(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    m = URL_RE.search(update.message.text or "")
    if not m:
        return await update.message.reply_text("ابعت لينك صحيح.")
    msg = await update.message.reply_text("جاري التنزيل...")
    async with lock:
        with tempfile.TemporaryDirectory() as d:
            try:
                path = await asyncio.to_thread(download, m.group(0), d)
                if not path or os.path.getsize(path) > 50 * 1024 * 1024:
                    return await msg.edit_text("الفيديو أكبر من 50 ميجا أو مش متاح.")
                with open(path, "rb") as f:
                    await update.message.reply_video(f, supports_streaming=True, read_timeout=120, write_timeout=120)
                await msg.delete()
            except Exception as e:
                logging.exception("fail")
                await msg.edit_text("معرفتش أنزل الفيديو (ممكن يكون خاص أو المنصة رافضة).")

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    app.run_webhook(listen="0.0.0.0", port=PORT, url_path=TOKEN,
                    webhook_url=f"{BASE_URL}/{TOKEN}", secret_token=SECRET,
                    drop_pending_updates=False)

if __name__ == "__main__":
    main()
