import os
import json
import time
import requests

EPISODE_JSON = os.environ.get("EPISODE_JSON", "episodes/episode.json")
VIDEO_PATH = os.environ.get("VIDEO_PATH", "build/output.mp4")
GRAPH_VERSION = os.environ.get("FB_GRAPH_VERSION", "v21.0")
BASE_URL = f"https://graph.facebook.com/{GRAPH_VERSION}"


def build_description(ep):
    title = str(ep.get("youtube_title") or ep.get("title") or "").replace("#Shorts", "#Reels").strip()
    desc = str(ep.get("youtube_description") or "").replace("#Shorts", "#Reels").strip()
    return "\n\n".join(p for p in (title, desc) if p)[:2200]


def main():
    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    page_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()

    if not page_id or not page_token:
        raise RuntimeError(
            "Missing FB_PAGE_ID or FB_PAGE_ACCESS_TOKEN! Add both in GitHub Repo -> "
            "Settings -> Secrets and variables -> Actions."
        )
    if not os.path.exists(VIDEO_PATH):
        raise FileNotFoundError(f"Video file not found: {VIDEO_PATH}")

    with open(EPISODE_JSON, "r", encoding="utf-8") as f:
        ep = json.load(f)

    description = build_description(ep)
    file_size = os.path.getsize(VIDEO_PATH)
    print(f"Uploading Facebook Reel ({file_size} bytes) to Page {page_id} ...")

    # Step 1: Initialize Reels upload session
    start_resp = requests.post(
        f"{BASE_URL}/{page_id}/video_reels",
        data={
            "upload_phase": "start",
            "access_token": page_token,
        },
        timeout=60,
    )
    if start_resp.status_code != 200:
        raise RuntimeError(f"FB Reel start failed ({start_resp.status_code}): {start_resp.text}")
    start_data = start_resp.json()
    video_id = start_data["video_id"]
    upload_url = start_data["upload_url"]
    print(f"Initialized FB Reel video_id={video_id}")

    # Step 2: Upload binary MP4 directly (no public URL needed!)
    with open(VIDEO_PATH, "rb") as vf:
        up_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {page_token}",
                "offset": "0",
                "file_size": str(file_size),
            },
            data=vf,
            timeout=180,
        )
    if up_resp.status_code != 200:
        raise RuntimeError(f"FB Reel upload failed ({up_resp.status_code}): {up_resp.text}")
    print("Binary upload complete!")

    # Step 3: Finish & publish as Public Reel
    finish_resp = requests.post(
        f"{BASE_URL}/{page_id}/video_reels",
        data={
            "access_token": page_token,
            "video_id": video_id,
            "upload_phase": "finish",
            "video_state": "PUBLISHED",
            "description": description,
        },
        timeout=60,
    )
    if finish_resp.status_code != 200:
        raise RuntimeError(f"FB Reel publish failed ({finish_resp.status_code}): {finish_resp.text}")
    print(f"SUCCESS! Facebook Reel published! video_id={video_id}")


if __name__ == "__main__":
    main()
