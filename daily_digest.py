import os
import re
import html
import json
import time
from pathlib import Path
import requests

GRAPH = "https://graph.facebook.com/v21.0"
SERIES_NAME = os.environ.get("SERIES_NAME", "ASTRA-VERSE")
FOLDER_ID = os.environ.get("GDRIVE_FOLDER_ID", "").strip()
POSTED_PATH = Path("episodes/posted_drive_ids.json")
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()
IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
IG_TOKEN = os.environ.get("IG_ACCESS_TOKEN", "").strip()
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
CB_KEY = os.environ.get("CB_KEY", "astra")


def count_pending_drive():
    if not FOLDER_ID:
        return 0, 0
    r = requests.get(f"https://drive.google.com/embeddedfolderview?id={FOLDER_ID}#list", timeout=20, headers={"User-Agent": "Mozilla/5.0"})
    if r.status_code != 200:
        return -1, 0
    mp4s, seen = [], set()
    for m in re.finditer(r'id="entry-([a-zA-Z0-9_-]+)".*?<div class="flip-entry-title">([^<]+)</div>', r.text, re.S):
        fid, nm = m.group(1), html.unescape(m.group(2)).strip()
        if fid not in seen and nm.lower().endswith(".mp4") and "[old" not in nm.lower():
            seen.add(fid)
            mp4s.append(fid)
    posted = {}
    if POSTED_PATH.exists():
        try:
            d = json.loads(POSTED_PATH.read_text(encoding="utf-8"))
            if isinstance(d, list):
                posted = {x: True for x in d}
            elif isinstance(d, dict):
                posted = {k: bool(v.get("instagram") or v.get("facebook")) for k, v in d.items()}
        except Exception:
            pass
    pend = [x for x in mp4s if not posted.get(x)]
    return len(mp4s), len(pend)


def fetch_ig_stats_and_comments():
    if not IG_USER_ID or not IG_TOKEN:
        return "IG: not configured", []
    prof = requests.get(
        f"{GRAPH}/{IG_USER_ID}",
        params={"fields": "username,followers_count,media_count", "access_token": IG_TOKEN},
        timeout=20,
    ).json()
    uname = prof.get("username", "IG")
    fol = prof.get("followers_count", "?")
    mc = prof.get("media_count", "?")
    media = requests.get(
        f"{GRAPH}/{IG_USER_ID}/media",
        params={"fields": "id,caption,like_count,comments_count,permalink,comments.limit(3){username,text}", "limit": 5, "access_token": IG_TOKEN},
        timeout=20,
    ).json().get("data", [])
    likes = sum(m.get("like_count", 0) for m in media)
    cmts_total = sum(m.get("comments_count", 0) for m in media)
    recent_cmts = []
    for m in media:
        for c in (m.get("comments") or {}).get("data", []):
            recent_cmts.append(f"• IG @{c.get('username','user')}: {c.get('text','')[:80]}")
    summary = f"📸 IG (@{uname}): {fol} followers | {mc} posts | ❤️{likes} 💬{cmts_total} (last 5)"
    return summary, recent_cmts[:5]


def fetch_fb_stats_and_comments():
    if not FB_PAGE_ID or not FB_TOKEN:
        return "FB: not configured", []
    pg = requests.get(
        f"{GRAPH}/{FB_PAGE_ID}",
        params={"fields": "name,followers_count,fan_count", "access_token": FB_TOKEN},
        timeout=20,
    ).json()
    name = pg.get("name", "FB Page")
    fol = pg.get("followers_count", pg.get("fan_count", "?"))
    posts = requests.get(
        f"{GRAPH}/{FB_PAGE_ID}/published_posts",
        params={"fields": "id,message,comments.limit(3){from,message}", "limit": 4, "access_token": FB_TOKEN},
        timeout=20,
    ).json().get("data", [])
    recent_cmts = []
    for p in posts:
        for c in (p.get("comments") or {}).get("data", []):
            who = (c.get("from") or {}).get("name", "User")
            recent_cmts.append(f"• FB {who}: {c.get('message','')[:80]}")
    summary = f"📘 FB ({name}): {fol} followers"
    return summary, recent_cmts[:5]


def main():
    total_drive, pend_drive = count_pending_drive()
    ig_line, ig_cmts = fetch_ig_stats_and_comments()
    fb_line, fb_cmts = fetch_fb_stats_and_comments()
    all_cmts = ig_cmts + fb_cmts
    cmt_block = "\n".join(all_cmts[:6]) if all_cmts else "• अभी कोई नया कमेंट नहीं आया।"

    text = (
        f"📊 डेली एनालिटिक्स व कमेंट रिपोर्ट — {SERIES_NAME}\n\n"
        f"{ig_line}\n"
        f"{fb_line}\n"
        f"📂 Drive: कुल {total_drive} वीडियो | पेंडिंग: {pend_drive}\n\n"
        f"💬 ताज़ा कमेंट्स (IG / FB):\n{cmt_block}"
    )
    print(text)
    if TG_TOKEN and TG_CHAT_ID:
        btns = [
            [
                {"text": f"🚀 {SERIES_NAME} POST", "callback_data": f"run:{CB_KEY}:all"},
                {"text": "📊 स्टेटस", "callback_data": "status:all"},
            ]
        ]
        r = requests.post(
            f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
            data={"chat_id": TG_CHAT_ID, "text": text[:3900], "reply_markup": json.dumps({"inline_keyboard": btns})},
            timeout=20,
        )
        print("Telegram digest HTTP:", r.status_code)


if __name__ == "__main__":
    main()
