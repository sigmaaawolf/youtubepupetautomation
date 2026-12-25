import os
import json
import time
import requests

EPISODE_PATH = os.environ.get("EPISODE_JSON", "episodes/episode.json")
SERIES_PATH = os.environ.get("SERIES_JSON", "episodes/current_series.json")
STATE_PATH = os.environ.get("STATE_JSON", "episodes/series_state.json")
DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
FALLBACK_MODELS = [DEFAULT_MODEL, "gemini-3.6-flash", "gemini-3.8-flash", "gemini-2.5-flash"]
# Deduplicate while preserving order
MODEL_CANDIDATES = list(dict.fromkeys([m for m in FALLBACK_MODELS if m]))

# Smart category rotation of 100% copyright-free public domain stories
# Alternates: Romantic Twist -> Horror/Suspense -> Mystery/Detective -> Folk/Moral
PUBLIC_DOMAIN_STORIES = [
    ("द गिफ्ट ऑफ द मैजाई (The Gift of the Magi)", "Romantic Twist", "O. Henry (1905) - Public Domain"),
    ("द मंकीज़ पॉ (The Monkey's Paw)", "Horror & Suspense", "W.W. Jacobs (1902) - Public Domain"),
    ("शरलॉक होम्स: द स्पेक्ल्ड बैंड (The Speckled Band)", "Mystery & Twist", "Arthur Conan Doyle (1892) - Public Domain"),
    ("विक्रम और बेताल (Vikram aur Betaal)", "Folk & Moral Twist", "Ancient Indian Classic - Public Domain"),
    ("लैला मजनूँ (Laila Majnu)", "Romantic Mystery", "Classical Folk Legend - Public Domain"),
    ("द टेल-टेल हार्ट (The Tell-Tale Heart)", "Horror & Suspense", "Edgar Allan Poe (1843) - Public Domain"),
    ("द लास्ट लीफ (The Last Leaf)", "Emotional Twist", "O. Henry (1907) - Public Domain"),
    ("ड्रैकुला: हवेली का राज़ (Dracula)", "Horror & Suspense", "Bram Stoker (1897) - Public Domain"),
    ("प्राइड एंड प्रेजुडिस (Pride and Prejudice)", "Romantic Twist", "Jane Austen (1813) - Public Domain"),
    ("द हाउंड ऑफ द बास्करविल्स (Hound of the Baskervilles)", "Mystery & Twist", "Arthur Conan Doyle (1902) - Public Domain"),
    ("हीर राँझा (Heer Ranjha)", "Romantic Folk Legend", "Classical Punjabi Legend - Public Domain"),
    ("स्लीपी होलो की रात (The Legend of Sleepy Hollow)", "Horror & Suspense", "Washington Irving (1820) - Public Domain"),
]

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except Exception:
                return default
    return default

def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    s, e = text.find("{"), text.rfind("}")
    if s == -1 or e == -1:
        raise ValueError(f"JSON not found in Gemini response: {text[:300]}")
    return json.loads(text[s:e + 1])

def pick_next_story(completed):
    for title, category, credit in PUBLIC_DOMAIN_STORIES:
        if title not in completed:
            return title, category, credit
    return PUBLIC_DOMAIN_STORIES[0]

def generate_10_part_series(story_title, category, story_credit):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY secret missing! Add your free Google AI Studio key in "
            "GitHub Repo -> Settings -> Secrets and variables -> Actions."
        )

    prompt = f"""
Tum ek viral Hindi YouTube Shorts storyteller ho (2D puppet animation channel).
Is copyright-free public domain classic par aadharit ek ORIGINAL, modern aur highly engaging **10-part Hindi dialogue series** likho:
- Story inspiration: "{story_title}" ({story_credit})
- Genre/Category: **{category}**

Rules:
- Characters: Sirf **Rohan** aur **Meera** (is kahani ko natural Indian setting mein adapt karo; dono ya toh khud kirdar hon ya ek-doosre ko yeh dilchasp kahani suna kar baat kar rahe hon).
- Language: Natural, crisp, emotional conversational Hindi in **Devanagari script**.
- **Strong 3-second hook**: Har part ki pehli line turant curiosity, emotion ya suspense jagane wali honi chahiye (jaise sawaal, warning, ya chaunka dene wala raaz).
- Total **10 connected parts** (Part 1 se Part 10 tak poori kahani: hook -> mystery/nok-jhok -> twist/mushkil -> climax -> powerful ending).
- Har part mein exact **6–8 natural dialogue turns** (total ~135–165 words per part, taaki har video kam se kam **60–75 second (1 minute+)** ki bane!).
- Parts 1 se 9 ke end mein ek zabardast **cliffhanger/twist** ho taaki viewer agla part zaroor dekhe.
- Part 10 mein satisfying, yaadgaar ending ho.
- YouTube titles mein **Hindi + English (Hinglish)** catchy words + `Part X/10 #Shorts` rakho.
- Dialogue text ke andar koi stage directions, brackets, ya emojis MAT likhna.

Sirf valid JSON object return karo in exact keys ke saath:
{{
  "series_title": "Short catchy Hindi series name",
  "category": "{category}",
  "inspired_by": "{story_credit}",
  "parts": [
    {{
      "part": 1,
      "episode_title": "Short Hindi title for part 1",
      "closing_line": "कल देखें भाग 2...",
      "youtube_title": "Catchy Hinglish title | Part 1/10 #Shorts",
      "youtube_description": "2-line Hindi summary + #Shorts #HindiStory #{category.replace(' ', '').replace('&', '')}",
      "lines": [
        {{"speaker": "Meera", "text": "..."}},
        {{"speaker": "Rohan", "text": "..."}}
      ]
    }}
  ]
}}
Ensure "parts" has EXACTLY 10 items (part 1 through 10).
""".strip()

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.9,
            "responseMimeType": "application/json",
        },
    }

    last_error = None
    series = None
    for attempt in range(1, 3):
        for model_name in MODEL_CANDIDATES:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            print(f"[Attempt {attempt}/2] Calling {model_name} ONCE for 10-part [{category}] series: {story_title} ...")
            try:
                resp = requests.post(url, json=payload, timeout=150)
                if resp.status_code in (404, 429, 503):
                    print(f"Model {model_name} returned HTTP {resp.status_code}, trying next fallback...")
                    last_error = f"{model_name}: HTTP {resp.status_code} {resp.text[:200]}"
                    continue
                resp.raise_for_status()
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                series = extract_json(raw_text)
                print(f"Success using model: {model_name}")
                break
            except Exception as exc:
                print(f"Model {model_name} failed ({exc}), trying next fallback...")
                last_error = exc
                continue
        if series is not None:
            break
        if attempt < 2:
            print("All models busy; waiting 15s before retry...")
            time.sleep(15)

    if series is None:
        raise RuntimeError(f"All Gemini models failed. Last error: {last_error}")

    parts = series.get("parts", [])
    if len(parts) < 10:
        raise ValueError(f"Expected 10 parts, got {len(parts)}")
    series["parts"] = parts[:10]
    for i, p in enumerate(series["parts"], start=1):
        p["part"] = i
        for ln in p.get("lines", []):
            if ln.get("speaker") not in ("Rohan", "Meera"):
                ln["speaker"] = "Meera"
            ln["text"] = str(ln.get("text", "")).strip()
    return series

def main():
    state = load_json(STATE_PATH, {
        "current_story_key": "",
        "next_part": 1,
        "completed_stories": []
    })
    series = load_json(SERIES_PATH, None)

    need_new = (
        not series
        or not isinstance(series.get("parts"), list)
        or len(series.get("parts", [])) < 10
        or state.get("next_part", 1) > 10
    )

    if need_new:
        if state.get("current_story_key"):
            if state["current_story_key"] not in state["completed_stories"]:
                state["completed_stories"].append(state["current_story_key"])
        story_title, category, story_credit = pick_next_story(state["completed_stories"])
        series = generate_10_part_series(story_title, category, story_credit)
        save_json(SERIES_PATH, series)
        state["current_story_key"] = story_title
        state["next_part"] = 1
        print(f"Created new 10-part [{category}] series: {series['series_title']}")
    else:
        print(f"Using cached series (0 API calls today!): {series['series_title']}")

    part_num = int(state["next_part"])
    p = series["parts"][part_num - 1]

    episode = {
        "title": series["series_title"],
        "subtitle": f"भाग {part_num} / 10 — {p.get('episode_title', '')}",
        "closing_line": p.get("closing_line", "कल देखें अगला भाग..." if part_num < 10 else "एक नई कहानी के साथ जल्द मिलेंगे।"),
        "youtube_title": str(p.get("youtube_title", f"{series['series_title']} | Part {part_num}/10 #Shorts"))[:100],
        "youtube_description": (
            p.get("youtube_description", "")
            + f"\n\nCategory: {series.get('category', '')}"
            + f"\nInspired by public domain classic: {series.get('inspired_by', '')}"
            + "\n#HindiStory #Shorts #PuppetAnimation #AstraShastra #MythologyHindi"
        ).strip(),
        "youtube_tags": ["astra shastra", "hindi mythology", "ancient indian weapons", "hindi shorts", "2d puppet animation"],
        "privacy_status": "public",
        "format": "shorts",
        "lines": p["lines"],
    }

    save_json(EPISODE_PATH, episode)
    state["next_part"] = part_num + 1
    save_json(STATE_PATH, state)

    print(f"Loaded Part {part_num}/10: {episode['youtube_title']}")

if __name__ == "__main__":
    main()
