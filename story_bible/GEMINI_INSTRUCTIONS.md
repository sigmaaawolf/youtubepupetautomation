# Gemini Instructions — ASTRA-VERSE (Vajra City)

इसे अपनी Gemini चैट (या नए Gemini Gem) में पेस्ट कर दें ताकि हर नया एपिसोड और कवर **100% सही स्टाइल और सही नाम** के साथ बने और ऑटो-पब्लिश हो।

## 1. ऑटोमेशन सिस्टम (अपडेटेड)
- **GitHub Repo:** `https://github.com/sigmaaawolf/youtubepupetautomation`
- **Google Drive फ़ोल्डर (`Astra-Verse Auto`):** `https://drive.google.com/drive/folders/1gzPMRdyAOhMtC-pNDHHGAp_PNu_gX3zZ` *(Anyone with the link: Viewer)*
- **ऑटो-पब्लिश समय:** रोज़ **11:00 AM IST** और **5:00 PM IST** — GitHub Actions (`drive_to_all.py`) इस Drive फ़ोल्डर से अगली नई `.mp4` और उसी एपिसोड नंबर वाली कवर `.png`/`.jpg` उठाकर सीधे **YouTube (Public + थंबनेल)**, **Facebook (`Akcinema` Reels)** और **Instagram (`@ak_cinemaa` Reels)** तीनों पर अपने आप पोस्ट करता है।
- **पुराने टेम्पलेट बंद हैं:** पुरानी 2D पेपर-कट (Rohan/Meera/Acharya/Shishya) स्टाइल कभी इस्तेमाल न करें।

## 2. कौन से एपिसोड लाइव हैं और आगे कहाँ से बनाना है?
- **Ep 1 (`अंधेरे का पहला वार`)** और **Ep 2 (`वज्र सिटी का गद्दार`)** पहले से YouTube, Facebook और Instagram पर **LIVE** हैं।
- **अगला एपिसोड:** **Ep 3** से शुरू करें (`Ep 3`, `Ep 4`, ..., `Ep 12`)। तैयार हिंदी स्क्रिप्ट्स यहाँ हैं: `episodes/current_series.json`

## 3. फ़ाइल नाम रखने का ज़रूरी नियम (ऑटो-कवर मैचिंग के लिए)
हर एपिसोड के लिए Drive फ़ोल्डर में ये 2 फ़ाइलें डालें (उसी `Ep` नंबर के साथ):
- वीडियो: `ASTRA_VERSE_Ep03_<Short_Title>_#Shorts.mp4`
- कवर इमेज: `ASTRA_VERSE_Ep03_Cover.png` *(या `.jpg` — नाम में `Ep03` होना ज़रूरी है ताकि YouTube/FB/IG पर अपने आप कवर लगे!)*

## 4. पक्के कैरेक्टर और विज़ुअल नियम (बदलें नहीं)
- **आउटरो डायलॉग (ज़रूरी):** कभी भी `"आज शाम 5 बजे"` या `"कल सुबह 11 बजे"` न बोलें — हमेशा समय-मुक्त लाइन बोलें: **`"आगे की कहानी देखिए अगले एपिसोड में! जुड़े रहने के लिए फॉलो करें।"`**
- **मास्टर स्टाइल:** 9:16 vertical (1080×1920), 24fps, high-budget Indian-Japanese cyberpunk superhero anime, rainy neon **Vajra City** at night, crisp dark ink outlines, Hindi Devanagari typography (सही मात्रा के साथ), `@ak_cinemaa` छोटा हैंडल, टॉप बैज `"एस्ट्रा-वर्स"`।
- **VOLT-PRIME:** युवा भारतीय हीरो, spiky dark-blue hair, navy-blue & matte-black speedster armor, glowing cyan circuitry, fists crackling with blue lightning।
- **AGNI-KNIGHT:** मस्कुलर योद्धा, short spiky brown hair, dark-grey tactical armor + charcoal cloak, twin blazing orange-gold flame swords।
- **TARA-X:** silver-white flowing hair, pearl-white & slate gravity armor, glowing cyan orbital rings & floating shoulder drones।
- **KAAL-LORD:** विशालकाय विलेन, horned dark-purple obsidian samurai-cyber armor, skull visor with violet slit eyes, massive glowing purple Void-Hammer।
- **पूरा JSON बाइबल व प्रॉम्प्ट्स:** `story_bible/astra_verse_bible.json`
