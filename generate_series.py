import os
import json
import time
import requests

EPISODE_PATH = os.environ.get("EPISODE_JSON", "episodes/episode.json")
SERIES_PATH = os.environ.get("SERIES_JSON", "episodes/current_series.json")
STATE_PATH = os.environ.get("STATE_JSON", "episodes/series_state.json")
DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
FALLBACK_MODELS = [DEFAULT_MODEL, "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3.6-flash", "gemini-3.8-flash"]
MODEL_CANDIDATES = list(dict.fromkeys([m for m in FALLBACK_MODELS if m]))

ASTRA_VERSE_ARCS = [
    ("ASTRA-VERSE Season 1 (Ep 3-12): काल-लॉर्ड का असली प्लान और वज्र सिटी का महायुद्ध", "Superhero Sci-Fi Anime", "ASTRA-VERSE Original Series - Vajra City"),
    ("ASTRA-VERSE Season 2 (Ep 13-22): ब्रह्मांड के नए दुश्मन और तारा-एक्स का रहस्य", "Superhero Sci-Fi Anime", "ASTRA-VERSE Original Series - Vajra City"),
    ("ASTRA-VERSE Season 3 (Ep 23-32): अग्नि-नाइट की उत्पत्ति और अंतिम शक्ति", "Superhero Sci-Fi Anime", "ASTRA-VERSE Original Series - Vajra City"),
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


def pick_next_arc(completed):
    for title, category, credit in ASTRA_VERSE_ARCS:
        if title not in completed:
            return title, category, credit
    return ASTRA_VERSE_ARCS[0]


def generate_10_part_series(story_title, category, story_credit):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY secret missing! Add your free Google AI Studio key in "
            "GitHub Repo -> Settings -> Secrets and variables -> Actions."
        )

    prompt = f"""
Tum ek viral Hindi Superhero Sci-Fi Anime Shorts writer ho (**ASTRA-VERSE** universe, Vajra City).
Ep 1 ("अंधेरे का पहला वार") aur Ep 2 ("वज्र सिटी का गद्दार") pehle hi upload ho chuke hain.
Ab aage ke **10 connected action-packed Hindi episodes** likho:
- Story Arc: "{story_title}" ({story_credit})
- Genre/Category: **{category}**

Cast (ONLY these characters):
- **VOLT-PRIME**: Lightning speedster hero (male)
- **AGNI-KNIGHT**: Twin flame blades hero (male)
- **TARA-X**: Orbital gravity heroine (female)
- **KAAL-LORD**: Main villain with void-hammer (male)

Rules:
- Setting: **Vajra City** (futuristic Indian sci-fi city).
- Language: Crisp, punchy, high-energy conversational Hindi in **Devanagari script**.
- **Strong 3-second hook**: Har episode ki pehli line suspense/action se shuru honi chahiye.
- Total **10 connected parts** (Ep 3 se Ep 12 tak).
- Har episode mein **6-8 natural dialogue turns** (~135-165 words, taaki video **60-75 seconds** ki bane).
- Har episode ke end mein zabardast **cliffhanger** (morning slot: "आगे की कहानी देखिए आज शाम 5 बजे!", evening slot: "आगे की कहानी देखिए कल सुबह 11 बजे!").
- Sirf valid JSON return karo, koi stage directions ya emojis dialogue mein MAT likho:
{{
  "series_title": "ASTRA-VERSE",
  "category": "{category}",
  "inspired_by": "{story_credit}",
  "parts": [
    {{
      "part": 1,
      "episode_title": "Short Hindi episode title",
      "closing_line": "आगे की कहानी देखिए आज शाम 5 बजे!",
      "youtube_title": "Catchy Hinglish title | ASTRA-VERSE Ep 3 #Shorts",
      "youtube_description": "2-line Hindi summary + #AstraVerse #VajraCity #HindiAnime #Shorts",
      "lines": [
        {{"speaker": "VOLT-PRIME", "text": "..."}},
        {{"speaker": "TARA-X", "text": "..."}}
      ]
    }}
  ]
}}
Ensure "parts" has EXACTLY 10 items.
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
            print(f"[Attempt {attempt}/2] Calling {model_name} ONCE for 10-part ASTRA-VERSE arc: {story_title} ...")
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
    valid_speakers = ("VOLT-PRIME", "AGNI-KNIGHT", "TARA-X", "KAAL-LORD")
    for i, p in enumerate(series["parts"], start=1):
        p["part"] = i
        for ln in p.get("lines", []):
            if ln.get("speaker") not in valid_speakers:
                ln["speaker"] = "VOLT-PRIME"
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
        story_title, category, story_credit = pick_next_arc(state["completed_stories"])
        series = generate_10_part_series(story_title, category, story_credit)
        save_json(SERIES_PATH, series)
        state["current_story_key"] = story_title
        state["next_part"] = 1
        print(f"Created new 10-part ASTRA-VERSE arc: {series['series_title']}")
    else:
        print(f"Using cached ASTRA-VERSE arc (0 API calls today!): {series['series_title']}")

    part_num = int(state["next_part"])
    p = series["parts"][part_num - 1]
    ep_display = part_num + 2  # Ep 1 & Ep 2 are already uploaded

    episode = {
        "title": "ASTRA-VERSE",
        "subtitle": f"एपिसोड {ep_display} — {p.get('episode_title', '')}",
        "closing_line": p.get("closing_line", "आगे की कहानी देखिए अगले एपिसोड में!"),
        "youtube_title": str(p.get("youtube_title", f"{p.get('episode_title', 'Vajra City')} | ASTRA-VERSE Ep {ep_display} #Shorts"))[:100],
        "youtube_description": (
            p.get("youtube_description", "")
            + "\n\n#AstraVerse #VajraCity #VoltPrime #AgniKnight #TaraX #KaalLord #HindiAnime #IndianSuperhero #Shorts"
        ).strip(),
        "youtube_tags": ["AstraVerse", "Vajra City", "Volt Prime", "Agni Knight", "Tara X", "Kaal Lord", "Hindi Anime", "Hindi Shorts"],
        "privacy_status": "public",
        "format": "shorts",
        "lines": p["lines"],
    }

    save_json(EPISODE_PATH, episode)
    state["next_part"] = part_num + 1
    save_json(STATE_PATH, state)

    print(f"Loaded ASTRA-VERSE Ep {ep_display} (arc part {part_num}/10): {episode['youtube_title']}")


if __name__ == "__main__":
    main()
