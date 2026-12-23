# Hindi 2D Puppet 10-Part Series Kit (v3 — Copyright-Free & Free Tier!)

Ye kit **public domain (copyright-free) famous classic stories** ko modern Hindi romantic **10-part YouTube Shorts series** mein tod kar roz ek-ek part automatic banata aur upload karta hai!

## Free Limit Kaise Bachata Hai?
- **10 din mein sirf 1 Gemini API call:** Pehle din `generate_series.py` poori 10-part series ek hi call mein likh kar `episodes/current_series.json` mein save kar deta hai.
- **Agle 9 din 0 API calls:** Roz sirf agla part (`भाग 2/10`, `भाग 3/10`...) nikal kar free Hindi voices (`edge-tts`) aur local FFmpeg se video render karta hai.
- **Day 11 par auto next story:** 10 parts khatam hote hi list ki agli public-domain story (*Laila Majnu, Gift of the Magi, Romeo & Juliet, Pride & Prejudice, Heer Ranjha, Shakuntala* etc.) apne aap shuru ho jati hai!

## Phone se Setup (4 Simple Steps)
1. [github.com](https://github.com) par ek naya **Private** repo banayein aur is ZIP ki saari files upload karein.
2. [aistudio.google.com/apikey](https://aistudio.google.com/apikey) se free API key copy karke GitHub repo ke **Settings → Secrets and variables → Actions** mein **`GEMINI_API_KEY`** naam se save karein.
3. **Test Run:** **Actions → Daily Hindi Puppet Series Short → Run workflow** dabayein (`upload_to_youtube: false`). 2 minute mein `Artifacts → hindi-puppet-short` se Part 1/10 MP4 download karke check karein!
4. **Auto-Upload:** Google Cloud se `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` add karne ke baad roz subah 9:00 AM IST par agla part apne aap YouTube par (`private`) upload hota rahega!
