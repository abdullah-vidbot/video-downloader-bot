# Video downloader bot (private)
Only approved Telegram IDs can use it. Sites: Instagram, Facebook, TikTok, X.

Environment variables (set in Render, never in the repo):
- BOT_TOKEN: from @BotFather
- WEBHOOK_SECRET: random, 32+ chars (letters, digits, - _)
- WEBHOOK_PATH: random, 24+ chars, different from the secret and the token
- ALLOWED_USER_IDS: comma-separated numeric Telegram IDs (send /id to the bot to see yours)
- Render provides the public URL itself.

Limits: 50 MB, 10 min video, 120 s per job, 5 downloads per 10 min per user, one job at a time.
