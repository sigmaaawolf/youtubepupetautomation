# ASTRA-VERSE Automation (`sigmaaawolf/youtubepupetautomation`)

**ASTRA-VERSE** — वज्र सिटी (Vajra City) की ओरिजिनल इंडियन साइबरपंक सुपरहीरो एनिमे सीरीज़ का **100% Pure Google Drive → YouTube + Facebook + Instagram** पब्लिशिंग रिपो।

> **कोई वीडियो रेंडरिंग कोड नहीं:** यह रिपो खुद कोई वीडियो नहीं बनाता। यह सिर्फ़ Google Drive फ़ोल्डर से तैयार `.mp4` और कवर `.png`/`.jpg` उठाकर सीधे तीनों प्लेटफ़ॉर्म पर पब्लिश करता है (ठीक `Neo-Kosala` की तरह)।

## फ़ाइल संरचना
- `drive_to_all.py` — Google Drive (`Astra-Verse Auto`: `1gzPMRdyAOhMtC-pNDHHGAp_PNu_gX3zZ`) → **YouTube (Public + थंबनेल)** + **Facebook (`Akcinema` Reels + कवर)** + **Instagram (`@ak_cinemaa` Reels + कवर)**।
- `.github/workflows/daily_puppet.yml` — रोज़ **11:00 AM IST** और **5:00 PM IST** पर चलता है (सभी 8 GitHub Secrets सुरक्षित हैं)।
- `episodes/posted_drive_ids.json` — हर प्लेटफ़ॉर्म का अलग-अलग स्टेटस (कोई डुप्लीकेट पोस्ट नहीं)।
- `story_bible/` — वर्ल्ड बाइबल (`astra_verse_bible.json`), Gemini गाइड (`GEMINI_INSTRUCTIONS.md`), टीज़र पोस्टर (`teaser_poster.jpg`), और चारों कैरेक्टर्स की रेफ़रेंस PNG (`characters/`)।
- `get_refresh_token.py` — लोकल YouTube OAuth हेल्पर (बैकअप)।
