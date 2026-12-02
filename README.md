# Deploy on Render (free, no card)
1. Make a free GitHub account, create a new repo, upload these 4 files (bot.py, requirements.txt, Dockerfile, README.md).
2. In Telegram open @BotFather, send /newbot, pick name/username, copy the token. Keep it private.
3. Sign up at render.com with GitHub. New + > Web Service > pick the repo > Language: Docker > Instance type: Free.
4. Environment variables: BOT_TOKEN = (token), WEBHOOK_SECRET = any random string.
5. Deploy. When it is live, open your bot in Telegram and send a video link.
Notes: free service sleeps after ~15 min idle, first message after sleep takes ~1 min. Redeploy now and then to update yt-dlp.
