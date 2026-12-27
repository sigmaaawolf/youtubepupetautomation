# ASTRA-VERSE Automation (`sigmaaawolf/youtubepupetautomation`)

**ASTRA-VERSE** — वज्र सिटी (Vajra City) की ओरिजिनल इंडियन साइबरपंक सुपरहीरो एनिमे सीरीज़ का ऑटोमेशन रिपो।

## मुख्य फ़ाइलें
- `story_bible/astra_verse_bible.json` — पूरा वर्ल्ड बाइबल, कलर पैलेट, विज़ुअल स्टाइल प्रॉम्प्ट्स, और **चारों कैरेक्टर्स (`VOLT-PRIME`, `AGNI-KNIGHT`, `TARA-X`, `KAAL-LORD`)** के इमेज-जनरेशन प्रॉम्प्ट्स।
- `episodes/current_series.json` — सीजन 1 के एपिसोड 3 से 12 तक की स्क्रिप्ट्स।
- `episodes/series_state.json` — अगली एपिसोड का ट्रैकर।
- `assets/` — वज्र सिटी साइबरपंक बैकग्राउंड्स (`bg1.png`, `bg2.png`) और बैकग्राउंड म्यूज़िक (`music.mp3`)।
- `upload_youtube.py`, `upload_facebook.py`, `upload_instagram.py`, `get_refresh_token.py` — YouTube, Facebook (`Akcinema`), और Instagram (`@ak_cinemaa`) पब्लिशिंग व OAuth स्क्रिप्ट्स।
- `.github/workflows/daily_puppet.yml` — GitHub Actions वर्कफ़्लो (सभी 8 GitHub Secrets सुरक्षित हैं)।

## पुराने टेम्पलेट से सुरक्षा
पुराने Rohan/Meera और "अस्त्र-शस्त्र के रहस्य" (`shishya.png`, पुराना मंदिर/हिमालय बैकग्राउंड, पुराना `episode.json`) हटा दिए गए हैं। GitHub Actions का CPU रनर असली Gemini 2K एनिमे नहीं बना सकता, इसलिए टेम्पलेट वीडियो फिर से न जाए इसके लिए ऑटो-शेड्यूल को सुरक्षित रूप से पॉज़ किया जा सकता है या Google Drive सिंक (जैसे `Neo-Kosala`) पर स्विच किया जा सकता है।

## लाइव असली एनिमे एपिसोड्स
- **Ep 1 (`अंधेरे का पहला वार`):** YouTube `TUEtbu08kko` | FB `Akcinema` | IG `@ak_cinemaa`
- **Ep 2 (`वज्र सिटी का गद्दार`):** YouTube `h4A8CpbAM-0` | FB `Akcinema` | IG `@ak_cinemaa`
