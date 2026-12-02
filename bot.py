import os, re, sys, asyncio, tempfile, glob, logging, secrets
from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, ContextTypes, filters
import safety

logging.basicConfig(level=logging.WARNING)

def need(name, minlen):
    v = os.environ.get(name, "")
    if len(v) < minlen:
        sys.exit(f"{name} must be set (at least {minlen} chars)")
    return v

TOKEN = need("BOT_TOKEN", 30)
WEBHOOK_SECRET = need("WEBHOOK_SECRET", 32)   # sent by Telegram in a header
WEBHOOK_PATH = need("WEBHOOK_PATH", 24)       # random URL path, unrelated to the token
if not re.fullmatch(r"[A-Za-z0-9_-]+", WEBHOOK_PATH) or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", WEBHOOK_SECRET):
    sys.exit("WEBHOOK_PATH / WEBHOOK_SECRET may only contain letters, digits, - and _")
if WEBHOOK_PATH in TOKEN or WEBHOOK_SECRET == WEBHOOK_PATH or TOKEN in (WEBHOOK_PATH, WEBHOOK_SECRET):
    sys.exit("WEBHOOK_PATH and WEBHOOK_SECRET must be separate from the token and each other")
BASE_URL = (os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("PUBLIC_URL") or "").rstrip("/")
if not BASE_URL.startswith("https://"):
    sys.exit("PUBLIC_URL / RENDER_EXTERNAL_URL must be an https URL")
PORT = int(os.environ.get("PORT", "10000"))
ALLOWED_IDS = {int(x) for x in os.environ.get("ALLOWED_USER_IDS", "").replace(" ", "").split(",") if x.isdigit()}

TIMEOUT_S = 120
MAX_BYTES = 49 * 1024 * 1024
URL_RE = re.compile(r"https?://\S+")
limiter = safety.RateLimiter(max_events=5, window_s=600)   # 5 downloads / 10 min / user
busy = asyncio.Semaphore(1)                                # one download at a time
safety.install_dns_guard()

def allowed(update: Update) -> bool:
    u, c = update.effective_user, update.effective_chat
    return bool(u and c and c.type == "private" and u.id in ALLOWED_IDS)

async def cmd_id(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    # Harmless: tells a person their own numeric id so it can be added to the allowlist.
    if update.effective_chat and update.effective_chat.type == "private" and update.effective_user:
        await update.message.reply_text(f"Your Telegram ID: {update.effective_user.id}")

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return  # silent for everyone else
    await update.message.reply_text("ابعتلي لينك فيديو من انستجرام / فيسبوك / تيك توك / X. (الحد الأقصى 50 ميجا)")

async def run_fetch(url: str, outdir: str) -> bool:
    p = await asyncio.create_subprocess_exec(
        sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fetch_worker.py"), url, outdir,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        await asyncio.wait_for(p.wait(), TIMEOUT_S)
    except asyncio.TimeoutError:
        p.kill(); await p.wait()
        return False
    return p.returncode == 0

async def handle(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):          # checked first: no parsing, no network for strangers
        return
    msg = update.message
    urls = URL_RE.findall(msg.text or "")
    if len(urls) != 1:
        return await msg.reply_text("ابعت لينك واحد بس.")
    try:
        url = safety.check_url_syntax(urls[0])
    except ValueError:
        return await msg.reply_text("المنصة دي مش مدعومة. المسموح: انستجرام، فيسبوك، تيك توك، X.")
    if not limiter.allow(update.effective_user.id):
        return await msg.reply_text("وصلت للحد المسموح (5 تنزيلات كل 10 دقايق). حاول بعدين.")
    if busy.locked():
        return await msg.reply_text("في تنزيل شغال دلوقتي، جرب بعد دقيقة.")
    async with busy:
        status = await msg.reply_text("جاري التنزيل...")
        try:
            final = await asyncio.to_thread(safety.follow_redirects, url)
        except Exception:
            return await status.edit_text("اللينك مش مقبول.")
        with tempfile.TemporaryDirectory() as d:
            ok = await run_fetch(final, d)
            files = glob.glob(f"{d}/*")
            if not ok or not files or os.path.getsize(files[0]) > MAX_BYTES:
                return await status.edit_text("معرفتش أنزل الفيديو (خاص، كبير، طويل، أو المنصة رفضت).")
            with open(files[0], "rb") as f:
                await msg.reply_video(f, supports_streaming=True, read_timeout=120, write_timeout=120)
            await status.delete()

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))
    app.run_webhook(listen="0.0.0.0", port=PORT, url_path=WEBHOOK_PATH,
                    webhook_url=f"{BASE_URL}/{WEBHOOK_PATH}", secret_token=WEBHOOK_SECRET,
                    allowed_updates=["message"], drop_pending_updates=True)

if __name__ == "__main__":
    main()
