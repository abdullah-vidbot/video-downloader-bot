"""Runs in a separate process so the parent can kill it on timeout. Usage: fetch_worker.py URL OUTDIR"""
import sys, resource
import safety
safety.install_dns_guard()
import yt_dlp

MAX_BYTES = 49 * 1024 * 1024
MAX_SECONDS_VIDEO = 600

def too_long(info, *, incomplete):
    d = info.get("duration")
    if d and d > MAX_SECONDS_VIDEO:
        return "video too long"

def main(url, outdir):
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_BYTES + 5 * 1024 * 1024,) * 2)
    opts = {
        "outtmpl": f"{outdir}/%(id)s.%(ext)s",
        "format": f"best[filesize<{MAX_BYTES}][ext=mp4]/best[filesize_approx<{MAX_BYTES}][ext=mp4]/best[filesize<{MAX_BYTES}]/worst[ext=mp4]",
        "max_filesize": MAX_BYTES,
        "match_filter": too_long,
        "noplaylist": True,
        "playlist_items": "1",
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "retries": 1,
        "enable_file_urls": False,
        "allowed_extractors": [r"(?i)instagram.*", r"(?i)facebook.*", r"(?i)tiktok.*", r"(?i)twitter.*"],
        "cachedir": False,
    }
    with yt_dlp.YoutubeDL(opts) as y:
        y.download([url])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
