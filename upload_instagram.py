import os
import json
import time
import requests

EPISODE_JSON = os.environ.get("EPISODE_JSON", "episodes/episode.json")
GRAPH_VERSION = os.environ.get("IG_GRAPH_VERSION", "v21.0")
BASE_URL = f"https://graph.facebook.com/{GRAPH_VERSION}"


def build_caption(ep):
    title = str(ep.get("youtube_title") or ep.get("title") or "").replace("#Shorts", "#Reels").strip()
    desc = str(ep.get("youtube_description") or "").replace("#Shorts", "#Reels").strip()
    extra_tags = "#InstagramReels #HindiStory #2DAnimation #ReelsIndia"
    parts = [p for p in (title, desc, extra_tags) if p]
    caption = "\n\n".join(parts)
    # Instagram caption limit is 2,200 characters
    return caption[:2200]


def main():
    ig_user_id = os.environ.get("IG_USER_ID", "").strip()
    access_token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    video_url = os.environ.get("IG_VIDEO_URL", "").strip()

    if not ig_user_id or not access_token:
        raise RuntimeError(
            "Missing IG_USER_ID or IG_ACCESS_TOKEN! Add both in GitHub Repo -> "
            "Settings -> Secrets and variables -> Actions."
        )
    if not video_url:
        raise RuntimeError(
            "Missing IG_VIDEO_URL! Pass a publicly accessible HTTPS MP4 URL."
        )

    with open(EPISODE_JSON, "r", encoding="utf-8") as f:
        ep = json.load(f)

    caption = build_caption(ep)
    print(f"Creating Instagram Reel container for IG_USER_ID={ig_user_id} ...")
    print(f"Video URL: {video_url}")

    # Step 1: Create Reels media container
    create_resp = requests.post(
        f"{BASE_URL}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true",
            "access_token": access_token,
        },
        timeout=60,
    )
    if create_resp.status_code != 200:
        raise RuntimeError(
            f"Instagram container creation failed ({create_resp.status_code}): {create_resp.text}"
        )
    creation_id = create_resp.json().get("id")
    if not creation_id:
        raise RuntimeError(f"No creation_id returned: {create_resp.text}")
    print(f"Container created: {creation_id}")

    # Step 2: Poll processing status (up to ~5 minutes)
    for attempt in range(1, 31):
        time.sleep(10)
        status_resp = requests.get(
            f"{BASE_URL}/{creation_id}",
            params={
                "fields": "status_code,status",
                "access_token": access_token,
            },
            timeout=30,
        )
        if status_resp.status_code != 200:
            print(f"[Poll {attempt}/30] HTTP {status_resp.status_code}: {status_resp.text}")
            continue
        data = status_resp.json()
        code = data.get("status_code")
        print(f"[Poll {attempt}/30] status_code={code} details={data.get('status')}")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram rejected media ({code}): {data}")
    else:
        raise TimeoutError("Timed out waiting for Instagram to process the Reel.")

    # Step 3: Publish the Reel
    publish_resp = requests.post(
        f"{BASE_URL}/{ig_user_id}/media_publish",
        data={
            "creation_id": creation_id,
            "access_token": access_token,
        },
        timeout=60,
    )
    if publish_resp.status_code != 200:
        raise RuntimeError(
            f"Instagram publish failed ({publish_resp.status_code}): {publish_resp.text}"
        )
    media_id = publish_resp.json().get("id")
    print(f"SUCCESS! Instagram Reel published! Media ID: {media_id}")


if __name__ == "__main__":
    main()
