import os
import json
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

EPISODE_JSON = os.environ.get("EPISODE_JSON", "episodes/episode.json")
VIDEO_PATH = "build/output.mp4"

def main():
    client_id = os.environ["YOUTUBE_CLIENT_ID"].strip()
    client_secret = os.environ["YOUTUBE_CLIENT_SECRET"].strip()
    refresh_token = os.environ["YOUTUBE_REFRESH_TOKEN"].strip()

    with open(EPISODE_JSON, "r", encoding="utf-8") as f:
        ep = json.load(f)

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())

    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": ep["youtube_title"][:100],
            "description": ep.get("youtube_description", ""),
            "tags": ep.get("youtube_tags", []),
            "categoryId": "24",  # Entertainment
            "defaultLanguage": "hi",
        },
        "status": {
            "privacyStatus": ep.get("privacy_status", "public"),
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(VIDEO_PATH, mimetype="video/mp4", resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    print("Uploading to YouTube...")
    response = None
    while response is None:
        status, response = req.next_chunk()
        if status:
            print(f"Uploaded {int(status.progress() * 100)}%")

    video_id = response["id"]
    print(f"SUCCESS! Video uploaded: https://youtube.com/watch?v={video_id}")

    thumb_path = ep.get("thumbnail_path") or os.environ.get("THUMBNAIL_PATH", "")
    if thumb_path and os.path.exists(thumb_path):
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumb_path, mimetype="image/png"),
            ).execute()
            print(f"SUCCESS! Thumbnail set from {thumb_path}")
        except Exception as exc:
            print(f"Note: Could not set custom thumbnail ({exc})")

if __name__ == "__main__":
    main()
