import os
import re
import html
import json
import time
import subprocess
from pathlib import Path
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

STATE_PATH = Path(os.environ.get("POSTED_STATE", "episodes/posted_drive_ids.json"))
DOWNLOAD_DIR = Path("build")
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

FOLDER_ID = os.environ.get("GDRIVE_FOLDER_ID", "").strip()
DRIVE_API_KEY = os.environ.get("GDRIVE_API_KEY", "").strip()

YT_CLIENT_ID = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
YT_CLIENT_SECRET = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
YT_REFRESH_TOKEN = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_PAGE_ACCESS_TOKEN = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()

IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
IG_ACCESS_TOKEN = os.environ.get("IG_ACCESS_TOKEN", "").strip()

ENABLE_YT = os.environ.get("ENABLE_YT", "true").strip().lower() == "true"
ENABLE_FB = os.environ.get("ENABLE_FB", "true").strip().lower() == "true"
ENABLE_IG = os.environ.get("ENABLE_IG", "true").strip().lower() == "true"

GH_TOKEN = os.environ.get("GH_TOKEN", "").strip()
GH_REPO = os.environ.get("GITHUB_REPOSITORY", "sigmaaawolf/youtubepupetautomation").strip()
TG_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
GRAPH_BASE = "https://graph.facebook.com/v21.0"
WORKFLOW_URL = f"https://github.com/{GH_REPO}/actions/workflows/daily_puppet.yml"
DRIVE_URL = f"https://drive.google.com/drive/folders/{FOLDER_ID}" if FOLDER_ID else ""


def send_telegram(text, buttons=None):
    """Send Hindi status alert with optional inline buttons. Silently skips if secrets not set."""
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        return
    payload = {
        "chat_id": TG_CHAT_ID,
        "text": text[:3900],
        "disable_web_page_preview": True,
    }
    if buttons:
        payload["reply_markup"] = json.dumps({"inline_keyboard": buttons})
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage",
            data=payload,
            timeout=20,
        )
        print(f"Telegram alert HTTP {r.status_code}")
    except Exception as exc:
        print(f"Note: Telegram alert failed ({exc})")


def load_posted():
    if STATE_PATH.exists():
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
            if isinstance(data, list):
                return {fid: {"youtube": True, "facebook": True, "instagram": True} for fid in data}
        except Exception:
            pass
    return {}


def save_posted(posted_map):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(posted_map, ensure_ascii=False, indent=2), encoding="utf-8")


def list_drive_mp4s_via_api(folder_id, api_key):
    url = "https://www.googleapis.com/drive/v3/files"
    params = {
        "q": f"'{folder_id}' in parents and trashed = false and mimeType = 'video/mp4'",
        "fields": "files(id,name,createdTime,size)",
        "orderBy": "createdTime asc",
        "key": api_key,
        "pageSize": 100,
    }
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json().get("files", [])


def list_drive_mp4s_via_public_page(folder_id):
    url = f"https://drive.google.com/embeddedfolderview?id={folder_id}#list"
    last_err = None
    r = None
    for attempt in range(1, 4):
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            break
        except Exception as exc:
            last_err = exc
            print(f"Drive list attempt {attempt}/3 failed ({exc}), retrying...")
            time.sleep(3 * attempt)
    if r is None:
        raise last_err
    files = []
    seen = set()
    for m in re.finditer(r'id="entry-([a-zA-Z0-9_-]+)".*?<div class="flip-entry-title">([^<]+)</div>', r.text, re.S):
        fid, name = m.group(1), html.unescape(m.group(2)).strip()
        if fid in seen:
            continue
        if name.lower().endswith(".mp4") and "[old" not in name.lower():
            seen.add(fid)
            files.append({"id": fid, "name": name})

    def sort_key(item):
        nums = re.findall(r"\d+", item["name"])
        return [int(n) for n in nums] if nums else [999999]

    files.sort(key=sort_key)
    return files


def download_drive_file(file_id, dst_path):
    url = f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t"
    last_err = None
    for attempt in range(1, 4):
        try:
            with requests.get(url, stream=True, timeout=180, allow_redirects=True) as r:
                r.raise_for_status()
                ct = r.headers.get("Content-Type", "")
                if "text/html" in ct.lower():
                    raise RuntimeError(
                        f"Google Drive returned HTML instead of file for {file_id}. "
                        "Make sure the folder is shared as 'Anyone with the link: Viewer'."
                    )
                with open(dst_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            f.write(chunk)
            return dst_path
        except Exception as exc:
            last_err = exc
            print(f"Drive download attempt {attempt}/3 failed for {file_id} ({exc}), retrying...")
            time.sleep(4 * attempt)
    raise last_err


def find_matching_cover(folder_id, video_name, api_key):
    m = re.search(r"(?:ep|episode|part)\s*[-_]?\s*(\d+)", video_name, re.I)
    if not m:
        return None
    ep_num = m.group(1)
    entries = []
    if api_key:
        r = requests.get(
            "https://www.googleapis.com/drive/v3/files",
            params={
                "q": f"'{folder_id}' in parents and trashed = false and (mimeType = 'image/png' or mimeType = 'image/jpeg')",
                "fields": "files(id,name)",
                "key": api_key,
                "pageSize": 100,
            },
            timeout=30,
        )
        if r.status_code == 200:
            entries = r.json().get("files", [])
    else:
        r = requests.get(f"https://drive.google.com/embeddedfolderview?id={folder_id}#list", timeout=30)
        if r.status_code == 200:
            for mm in re.finditer(r'id="entry-([a-zA-Z0-9_-]+)".*?<div class="flip-entry-title">([^<]+)</div>', r.text, re.S):
                entries.append({"id": mm.group(1), "name": html.unescape(mm.group(2)).strip()})

    pat = re.compile(rf"(?:ep|episode|part)\s*[-_]?\s*0*{ep_num}(?!\d)", re.I)
    for e in entries:
        nm = e["name"].lower()
        if nm.endswith((".png", ".jpg", ".jpeg")) and pat.search(nm):
            raw = DOWNLOAD_DIR / f"cover_raw_{e['id']}{Path(nm).suffix}"
            jpg = DOWNLOAD_DIR / "cover.jpg"
            try:
                download_drive_file(e["id"], raw)
                subprocess.run(
                    ["ffmpeg", "-y", "-i", str(raw), "-vf", "scale=1080:-2", "-q:v", "3", str(jpg)],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return jpg
            except Exception as exc:
                print(f"Note: matching cover skipped ({exc})")
    return None


def make_titles_and_captions(filename):
    base = Path(filename).stem.replace("_", " ")
    base = base.replace("#Shorts", "").replace("#Reels", "").strip(" -_|")
    yt_title = f"{base} #Shorts"[:100]
    yt_desc = (
        f"{base}\n\n"
        "ASTRA-VERSE — वज्र सिटी की सुपरहीरो साइबरपंक एनिमे सीरीज़! अगला एपिसोड जल्द आ रहा है।\n\n"
        "#AstraVerse #VajraCity #VoltPrime #AgniKnight #TaraX #KaalLord #HindiAnime #IndianSuperhero #Shorts"
    )
    meta_cap = (
        f"{base} #Reels\n\n"
        "ASTRA-VERSE — वज्र सिटी की सुपरहीरो साइबरपंक एनिमे सीरीज़!\n"
        "फॉलो करें @ak_cinemaa अगले एपिसोड के लिए!\n\n"
        "#AstraVerse #VajraCity #HindiAnime #IndianSuperhero #ReelsIndia"
    )[:2200]
    return yt_title, yt_desc, meta_cap


def upload_cover_to_release(cover_jpg, tag="astraverse-media"):
    if not GH_TOKEN or not cover_jpg or not cover_jpg.exists():
        return ""
    hdrs = {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}
    r = requests.get(f"https://api.github.com/repos/{GH_REPO}/releases/tags/{tag}", headers=hdrs, timeout=30)
    if r.status_code == 200:
        rel = r.json()
    else:
        cr = requests.post(
            f"https://api.github.com/repos/{GH_REPO}/releases",
            headers=hdrs,
            json={"tag_name": tag, "name": "ASTRA-VERSE Media", "body": "Public media assets for Meta publishing."},
            timeout=30,
        )
        cr.raise_for_status()
        rel = cr.json()
    asset_name = "latest_drive_cover.jpg"
    for a in rel.get("assets", []):
        if a["name"] == asset_name:
            requests.delete(f"https://api.github.com/repos/{GH_REPO}/releases/assets/{a['id']}", headers=hdrs, timeout=30)
    up_url = rel["upload_url"].split("{", 1)[0]
    with open(cover_jpg, "rb") as f:
        up = requests.post(up_url, params={"name": asset_name}, headers={**hdrs, "Content-Type": "image/jpeg"}, data=f, timeout=120)
    up.raise_for_status()
    return up.json()["browser_download_url"]


def publish_youtube(video_path, cover_jpg, yt_title, yt_desc):
    creds = Credentials(
        token=None,
        refresh_token=YT_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=YT_CLIENT_ID,
        client_secret=YT_CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": yt_title,
            "description": yt_desc,
            "tags": ["AstraVerse", "Vajra City", "Volt Prime", "Agni Knight", "Tara X", "Kaal Lord", "Hindi Anime", "Shorts"],
            "categoryId": "24",
            "defaultLanguage": "hi",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True))
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"YT upload {int(status.progress() * 100)}%")
    vid = resp["id"]
    print(f"SUCCESS YOUTUBE! https://youtube.com/watch?v={vid}")
    if cover_jpg and cover_jpg.exists():
        try:
            youtube.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(cover_jpg), mimetype="image/jpeg")).execute()
            print("SUCCESS YOUTUBE THUMBNAIL!")
        except Exception as exc:
            print(f"Note: YT thumbnail skipped ({exc})")
    return vid


def publish_facebook(video_path, cover_jpg, caption):
    fsize = video_path.stat().st_size
    s = requests.post(f"{GRAPH_BASE}/{FB_PAGE_ID}/video_reels", data={"upload_phase": "start", "access_token": FB_PAGE_ACCESS_TOKEN}, timeout=60)
    if s.status_code != 200:
        raise RuntimeError(f"FB start failed ({s.status_code}): {s.text}")
    sd = s.json()
    vid, up_url = sd["video_id"], sd["upload_url"]
    with open(video_path, "rb") as vf:
        u = requests.post(up_url, headers={"Authorization": f"OAuth {FB_PAGE_ACCESS_TOKEN}", "offset": "0", "file_size": str(fsize)}, data=vf, timeout=180)
    if u.status_code != 200:
        raise RuntimeError(f"FB upload failed ({u.status_code}): {u.text}")
    fin = requests.post(
        f"{GRAPH_BASE}/{FB_PAGE_ID}/video_reels",
        data={"access_token": FB_PAGE_ACCESS_TOKEN, "video_id": vid, "upload_phase": "finish", "video_state": "PUBLISHED", "description": caption},
        timeout=60,
    )
    if fin.status_code != 200:
        raise RuntimeError(f"FB publish failed ({fin.status_code}): {fin.text}")
    print(f"SUCCESS FB REEL! https://www.facebook.com/reel/{vid}/")
    if cover_jpg and cover_jpg.exists():
        time.sleep(5)
        with open(cover_jpg, "rb") as cf:
            tr = requests.post(
                f"{GRAPH_BASE}/{vid}/thumbnails",
                data={"access_token": FB_PAGE_ACCESS_TOKEN, "is_preferred": "true"},
                files={"source": ("cover.jpg", cf, "image/jpeg")},
                timeout=60,
            )
        print(f"FB cover resp ({tr.status_code}): {tr.text}")
    return vid


def publish_instagram(video_url, cover_url, caption):
    payload = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": IG_ACCESS_TOKEN,
    }
    if cover_url:
        payload["cover_url"] = cover_url
    c = requests.post(f"{GRAPH_BASE}/{IG_USER_ID}/media", data=payload, timeout=60)
    if c.status_code != 200:
        raise RuntimeError(f"IG create failed ({c.status_code}): {c.text}")
    cid = c.json()["id"]
    print(f"IG container created: {cid}")
    for i in range(1, 31):
        time.sleep(10)
        st = requests.get(f"{GRAPH_BASE}/{cid}", params={"fields": "status_code,status", "access_token": IG_ACCESS_TOKEN}, timeout=30)
        d = st.json() if st.status_code == 200 else {}
        code = d.get("status_code")
        print(f"[IG Poll {i}/30] {code} ({d.get('status')})")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"IG rejected video ({code}): {d}")
    pub = requests.post(f"{GRAPH_BASE}/{IG_USER_ID}/media_publish", data={"creation_id": cid, "access_token": IG_ACCESS_TOKEN}, timeout=60)
    if pub.status_code != 200:
        raise RuntimeError(f"IG publish failed ({pub.status_code}): {pub.text}")
    mid = pub.json()["id"]
    print(f"SUCCESS IG REEL! media_id={mid}")
    return mid


def is_fully_done(record):
    if ENABLE_YT and YT_CLIENT_ID and YT_CLIENT_SECRET and YT_REFRESH_TOKEN and not record.get("youtube"):
        return False
    if ENABLE_FB and FB_PAGE_ID and FB_PAGE_ACCESS_TOKEN and not record.get("facebook"):
        return False
    if ENABLE_IG and IG_USER_ID and IG_ACCESS_TOKEN and not record.get("instagram"):
        return False
    return True


def main():
    if not FOLDER_ID:
        print(
            "SKIP: GDRIVE_FOLDER_ID secret not set yet.\n"
            "Create Google Drive folder 'Astra-Verse Auto', share as 'Anyone with the link: Viewer', "
            "and add its folder ID as GitHub Secret 'GDRIVE_FOLDER_ID'."
        )
        return

    print(f"Scanning ASTRA-VERSE Google Drive folder {FOLDER_ID} ...")
    files = list_drive_mp4s_via_api(FOLDER_ID, DRIVE_API_KEY) if DRIVE_API_KEY else list_drive_mp4s_via_public_page(FOLDER_ID)
    print(f"Found {len(files)} MP4 file(s) in Drive folder.")
    posted = load_posted()
    pending = [f for f in files if not is_fully_done(posted.get(f["id"], {}))]
    if not pending:
        print("No new unposted ASTRA-VERSE MP4 videos in Drive right now.")
        btns = [[{"text": "🚀 अभी दोबारा चेक / POST करें", "callback_data": "run:astra"}], [{"text": "📊 स्टेटस", "callback_data": "status:all"}]]
        if DRIVE_URL:
            btns.append([{"text": "📂 Astra-Verse Auto Drive", "url": DRIVE_URL}])
        send_telegram(
            "⚠️ ASTRA-VERSE: अभी Google Drive फ़ोल्डर में कोई नया एपिसोड MP4 नहीं मिला।\n"
            "Gemini में नया एपिसोड तैयार होते ही नीचे बटन दबाते ही यहीं से POST शुरू हो जाएगा।",
            btns,
        )
        return

    target = pending[0]
    fid = target["id"]
    rec = posted.get(fid, {"name": target["name"], "youtube": False, "facebook": False, "instagram": False})
    print(f"Next Drive video: {target['name']} (id={fid}) status={rec}")

    mp4_path = DOWNLOAD_DIR / "drive_reel.mp4"
    download_drive_file(fid, mp4_path)
    cover_jpg = find_matching_cover(FOLDER_ID, target["name"], DRIVE_API_KEY)
    yt_title, yt_desc, meta_cap = make_titles_and_captions(target["name"])

    errors = []
    # 1. YouTube
    if ENABLE_YT and YT_CLIENT_ID and YT_CLIENT_SECRET and YT_REFRESH_TOKEN and not rec.get("youtube"):
        try:
            yt_id = publish_youtube(mp4_path, cover_jpg, yt_title, yt_desc)
            rec["youtube"] = yt_id
        except Exception as exc:
            print(f"YOUTUBE ERROR: {exc}")
            errors.append(f"YouTube: {exc}")

    # 2. Facebook
    if ENABLE_FB and FB_PAGE_ID and FB_PAGE_ACCESS_TOKEN and not rec.get("facebook"):
        try:
            fb_id = publish_facebook(mp4_path, cover_jpg, meta_cap)
            rec["facebook"] = fb_id
        except Exception as exc:
            print(f"FACEBOOK ERROR: {exc}")
            errors.append(f"Facebook: {exc}")

    # 3. Instagram (direct public Drive URL — no GitHub Release upload timeout)
    if ENABLE_IG and IG_USER_ID and IG_ACCESS_TOKEN and not rec.get("instagram"):
        try:
            direct_drive_url = f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
            cover_url = ""
            try:
                cover_url = upload_cover_to_release(cover_jpg)
            except Exception as cexc:
                print(f"Note: cover upload skipped ({cexc})")
            ig_id = publish_instagram(direct_drive_url, cover_url, meta_cap)
            rec["instagram"] = ig_id
        except Exception as exc:
            print(f"INSTAGRAM ERROR: {exc}")
            errors.append(f"Instagram: {exc}")

    posted[fid] = rec
    save_posted(posted)
    print(f"Saved state to {STATE_PATH}: {rec}")

    if errors:
        err_short = "\n".join(f"• {e[:220]}" for e in errors)
        btns = [
            [{"text": "🚀 तीनों Retry करें", "callback_data": "run:astra:all"}],
            [
                {"text": "▶ सिर्फ़ YT", "callback_data": "run:astra:yt"},
                {"text": "📘 सिर्फ़ FB", "callback_data": "run:astra:fb"},
                {"text": "📸 सिर्फ़ IG", "callback_data": "run:astra:ig"},
            ],
        ]
        if DRIVE_URL:
            btns.append([{"text": "📂 Drive फ़ोल्डर खोलें", "url": DRIVE_URL}])
        send_telegram(
            f"❌ ASTRA-VERSE पोस्ट अधूरा / फेल!\n"
            f"फ़ाइल: {target['name']}\n\n"
            f"YT: {'✅' if rec.get('youtube') else '❌'} | "
            f"FB: {'✅' if rec.get('facebook') else '❌'} | "
            f"IG: {'✅' if rec.get('instagram') else '❌'}\n\n"
            f"कारण:\n{err_short}",
            btns,
        )
        raise RuntimeError(" | ".join(errors))
    else:
        row = []
        if isinstance(rec.get("youtube"), str) and rec.get("youtube"):
            row.append({"text": "▶ YouTube", "url": f"https://youtube.com/watch?v={rec['youtube']}"})
        if isinstance(rec.get("facebook"), str) and rec.get("facebook"):
            row.append({"text": "📘 Facebook", "url": f"https://www.facebook.com/reel/{rec['facebook']}/"})
        btns = [row] if row else []
        btns.append([{"text": "📸 Instagram (@ak_cinemaa)", "url": "https://www.instagram.com/ak_cinemaa/"}])
        send_telegram(
            f"✅ ASTRA-VERSE नया एपिसोड LIVE हो गया!\n"
            f"फ़ाइल: {target['name']}\n"
            f"YT: {'✅' if rec.get('youtube') else '⏭️'} | "
            f"FB: {'✅' if rec.get('facebook') else '⏭️'} | "
            f"IG: {'✅' if rec.get('instagram') else '⏭️'}",
            btns,
        )


if __name__ == "__main__":
    main()
