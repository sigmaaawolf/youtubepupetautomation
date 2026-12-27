# ASTRA-VERSE Automation (`sigmaaawolf/youtubepupetautomation`)

**ASTRA-VERSE** — वज्र सिटी (Vajra City) की ओरिजिनल इंडियन साइबरपंक सुपरहीरो एनिमे सीरीज़ का **डायरेक्ट Google Drive → YouTube + Facebook + Instagram** ऑटोमेशन रिपो (ठीक `Neo-Kosala` की तरह!)।

## कैसे काम करता है?
- **स्रोत (Google Drive):** अपना `Astra-Verse Auto` फ़ोल्डर (*Anyone with the link: Viewer*) बनाकर उसका ID GitHub Secrets में **`GDRIVE_FOLDER_ID`** नाम से सेव करें।
- **ऑटो-पब्लिश:** `.github/workflows/daily_puppet.yml` रोज़ **11:00 AM IST** और **5:00 PM IST** पर `drive_to_all.py` चलाकर Drive की अगली असली एनिमे MP4 (+ मिलती हुई कवर PNG/JPG) सीधे तीनों प्लेटफॉर्म पर पोस्ट करता है:
  1. **YouTube** (Public + Custom Thumbnail)
  2. **Facebook Page Reels** (`Akcinema` + Custom Cover)
  3. **Instagram Reels** (`@ak_cinemaa` + Cover)
- **कोई डुप्लीकेट नहीं:** हर प्लेटफ़ॉर्म का स्टेटस `episodes/posted_drive_ids.json` में अलग-अलग सेव होता है।
- **नोट:** Ep 1 और Ep 2 पहले से लाइव हैं, इसलिए Drive फ़ोल्डर में **Ep 3 से आगे के वीडियो** ही रखें।

## मुख्य फ़ाइलें
- `drive_to_all.py` — Google Drive → YouTube + Facebook + Instagram डायरेक्ट सिंक इंजन।
- `.github/workflows/daily_puppet.yml` — ऑटोमेशन वर्कफ़्लो (सभी 8 GitHub Secrets सुरक्षित हैं)।
- `story_bible/astra_verse_bible.json` — पूरा वर्ल्ड बाइबल, कलर पैलेट, और **चारों कैरेक्टर्स (`VOLT-PRIME`, `AGNI-KNIGHT`, `TARA-X`, `KAAL-LORD`)** के इमेज-जनरेशन प्रॉम्प्ट्स।
- `assets/` — वज्र सिटी बैकग्राउंड्स (`bg1.png`, `bg2.png`), चारों हीरो/विलेन के ट्रांसपेरेंट PNG कटआउट्स, और म्यूज़िक।
- `episodes/current_series.json` — Ep 3 से Ep 12 तक की तैयार स्क्रिप्ट्स।
- `episodes/posted_drive_ids.json` — पोस्ट हो चुकी Drive फ़ाइलों का रिकॉर्ड।

## लाइव असली एनिमे एपिसोड्स
- **Ep 1 (`अंधेरे का पहला वार`):** YouTube `TUEtbu08kko` | FB `Akcinema` | IG `@ak_cinemaa`
- **Ep 2 (`वज्र सिटी का गद्दार`):** YouTube `h4A8CpbAM-0` | FB `Akcinema` | IG `@ak_cinemaa`
