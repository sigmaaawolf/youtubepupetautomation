import os
import json
import glob
import math
import wave
import random
import asyncio
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# Optional free Hindi TTS (edge-tts)
try:
    import edge_tts
    HAS_EDGE_TTS = True
except ImportError:
    HAS_EDGE_TTS = False

# ---------------------------------------------------------
# ASTRA-VERSE Config & Paths
# ---------------------------------------------------------
EPISODE_JSON = os.environ.get("EPISODE_JSON", "episodes/episode.json")
ASSETS_DIR = "assets"
BUILD_DIR = "build"
os.makedirs(BUILD_DIR, exist_ok=True)

OUTPUT_MP4 = os.path.join(BUILD_DIR, "output.mp4")
RAW_VIDEO = os.path.join(BUILD_DIR, "video_no_audio.mp4")
MIXED_AUDIO = os.path.join(BUILD_DIR, "mixed_audio.wav")

FONT_SERIF_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Bold.ttf",
]
FONT_SANS_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
]
FONT_SANS_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
]

# Character metadata (matches story_bible/astra_verse_bible.json)
CHARACTER_META = {
    "VOLT-PRIME": {
        "file": "volt_prime.png",
        "voice": "hi-IN-MadhurNeural",
        "rate": "-2%",
        "glow": (30, 144, 255),
        "pill": (24, 118, 224),
        "side": "left",
        "height_shorts": 860,
        "height_wide": 500,
    },
    "AGNI-KNIGHT": {
        "file": "agni_knight.png",
        "voice": "hi-IN-MadhurNeural",
        "rate": "-7%",
        "glow": (255, 107, 26),
        "pill": (214, 78, 18),
        "side": "left",
        "height_shorts": 880,
        "height_wide": 510,
    },
    "TARA-X": {
        "file": "tara_x.png",
        "voice": "hi-IN-SwaraNeural",
        "rate": "-4%",
        "glow": (56, 226, 236),
        "pill": (28, 152, 168),
        "side": "right",
        "height_shorts": 870,
        "height_wide": 505,
    },
    "KAAL-LORD": {
        "file": "kaal_lord.png",
        "voice": "hi-IN-MadhurNeural",
        "rate": "-14%",
        "glow": (155, 48, 255),
        "pill": (122, 34, 200),
        "side": "right",
        "height_shorts": 940,
        "height_wide": 545,
    },
}


def pick_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    for pattern in (
        "/usr/share/fonts/**/*Devanagari*.ttf",
        "/usr/share/fonts/**/*Deva*.ttf",
        "/usr/share/fonts/**/*.ttf",
    ):
        matches = sorted(glob.glob(pattern, recursive=True))
        if matches:
            print(f"Using fallback font: {matches[0]}")
            return matches[0]
    raise FileNotFoundError(f"Hindi Devanagari font not found. Tried: {candidates}")


def crop_to_alpha_bbox(img):
    arr = np.array(img)
    ys, xs = np.where(arr[:, :, 3] > 20)
    if len(xs) == 0 or len(ys) == 0:
        return img
    pad = 10
    return img.crop((
        max(0, int(xs.min()) - pad),
        max(0, int(ys.min()) - pad),
        min(img.width, int(xs.max()) + pad),
        min(img.height, int(ys.max()) + pad),
    ))


def make_glow(img, color=(30, 144, 255), radius=20):
    glow = Image.new("RGBA", img.size, (*color, 0))
    glow.putalpha(img.split()[3].filter(ImageFilter.GaussianBlur(radius)))
    return glow


def ease_out_cubic(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def wrap_hindi_text(draw, text, font, max_width):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        bb = draw.textbbox((0, 0), cand, font=font)
        if bb[2] - bb[0] <= max_width or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def load_character_sprites(is_shorts):
    sprites = {}
    for name, meta in CHARACTER_META.items():
        path = os.path.join(ASSETS_DIR, meta["file"])
        if not os.path.exists(path):
            print(f"Warning: character sprite missing: {path}")
            continue
        raw = crop_to_alpha_bbox(Image.open(path).convert("RGBA"))
        target_h = meta["height_shorts"] if is_shorts else meta["height_wide"]
        target_w = max(1, int(raw.width * target_h / max(1, raw.height)))
        img = raw.resize((target_w, target_h), Image.LANCZOS)
        # Keep Kaal-Lord facing left (right side) & heroes facing right when on left
        glow = make_glow(img, meta["glow"], 22)
        sprites[name] = {"img": img, "glow": glow, "meta": meta}
    return sprites


async def synthesize_lines(lines):
    if not HAS_EDGE_TTS:
        raise RuntimeError("edge-tts is not installed. Run: pip install edge-tts")
    audio_parts = []
    for idx, item in enumerate(lines):
        spk = item.get("speaker", "VOLT-PRIME")
        text = str(item.get("text", "")).strip()
        meta = CHARACTER_META.get(spk, CHARACTER_META["VOLT-PRIME"])
        mp3_path = os.path.join(BUILD_DIR, f"line_{idx:02d}.mp3")
        wav_path = os.path.join(BUILD_DIR, f"line_{idx:02d}.wav")
        last_err = None
        for attempt in range(1, 4):
            try:
                comm = edge_tts.Communicate(text, meta["voice"], rate=meta["rate"])
                await comm.save(mp3_path)
                if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 0:
                    last_err = None
                    break
                last_err = RuntimeError(f"Empty MP3 generated for line {idx}")
            except Exception as exc:
                last_err = exc
                print(f"edge-tts attempt {attempt}/3 failed for line {idx}: {exc}")
                await asyncio.sleep(2 * attempt)
        if last_err is not None:
            raise last_err
        subprocess.run([
            "ffmpeg", "-y", "-i", mp3_path,
            "-ar", "24000", "-ac", "1", wav_path
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with wave.open(wav_path, "rb") as wf:
            dur = wf.getnframes() / wf.getframerate()
        audio_parts.append((spk, text, wav_path, dur))
    return audio_parts


def build_dialogue_and_timeline(audio_parts, intro_pad=2.1, gap=0.38):
    sr = 24000
    chunks = [np.zeros(int(intro_pad * sr), dtype=np.int16)]
    silence_gap = np.zeros(int(gap * sr), dtype=np.int16)
    timeline = []
    t = intro_pad
    for spk, text, wav_path, dur in audio_parts:
        with wave.open(wav_path, "rb") as wf:
            data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        chunks.append(data)
        timeline.append((t, t + dur, spk, text))
        t += dur
        chunks.append(silence_gap)
        t += gap
    chunks.append(np.zeros(int(3.2 * sr), dtype=np.int16))
    min_samples = int(60.5 * sr)
    cur_len = sum(len(c) for c in chunks)
    if cur_len < min_samples:
        chunks.append(np.zeros(min_samples - cur_len, dtype=np.int16))
    full = np.concatenate(chunks)
    dlg_wav = os.path.join(BUILD_DIR, "dialogue_full.wav")
    with wave.open(dlg_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(full.tobytes())
    total_dur = len(full) / sr
    return dlg_wav, timeline, total_dur, full.astype(np.float32) / 32768.0, sr


def fit_cover(img, target_w, target_h, scale=1.0):
    bw, bh = img.size
    ratio = max(target_w / bw, target_h / bh) * scale
    nw, nh = int(bw * ratio), int(bh * ratio)
    resized = img.resize((nw, nh), Image.LANCZOS)
    left = max(0, (nw - target_w) // 2)
    top = max(0, (nh - target_h) // 2)
    return resized.crop((left, top, left + target_w, top + target_h))


def draw_lightning_bolt(draw, x0, y0, x1, y1, color, rng, width=3):
    pts = [(x0, y0)]
    steps = 6
    for i in range(1, steps):
        frac = i / steps
        px = x0 + (x1 - x0) * frac + rng.uniform(-24, 24)
        py = y0 + (y1 - y0) * frac + rng.uniform(-12, 12)
        pts.append((px, py))
    pts.append((x1, y1))
    draw.line(pts, fill=color, width=width)


def main():
    with open(EPISODE_JSON, "r", encoding="utf-8") as f:
        ep = json.load(f)

    is_shorts = ep.get("format", "shorts") == "shorts"
    W, H = (1080, 1920) if is_shorts else (1280, 720)
    FPS = 30

    print("Generating ASTRA-VERSE Hindi voices with edge-tts...")
    audio_parts = asyncio.run(synthesize_lines(ep["lines"]))
    dlg_wav, timeline, DURATION, wave_f32, sr = build_dialogue_and_timeline(audio_parts)
    TOTAL_FRAMES = int(DURATION * FPS)
    print(f"Total video duration: {DURATION:.2f}s ({TOTAL_FRAMES} frames, {W}x{H})")

    # Speech envelope for reactive character energy glow & motion
    env = np.zeros(TOTAL_FRAMES, dtype=np.float32)
    win = int(sr / FPS)
    for fi in range(TOTAL_FRAMES):
        i0 = fi * win
        if i0 + win < len(wave_f32):
            env[fi] = np.sqrt(np.mean(wave_f32[i0:i0 + win] ** 2))
    peak = np.percentile(env[env > 0.005], 95) if np.any(env > 0.005) else 1.0
    env = np.clip(env / max(peak, 1e-5), 0.0, 1.0)

    # Background music mix
    music_path = None
    for cand in ["music.mp3", "music.wav", "music.m4a"]:
        p = os.path.join(ASSETS_DIR, cand)
        if os.path.exists(p):
            music_path = p
            break
    if music_path:
        fc = (
            f"[0:a]atrim=0:{DURATION:.3f},asetpts=PTS-STARTPTS,volume=0.16,"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={max(0, DURATION-2.5):.3f}:d=2.5[m];"
            f"[1:a]volume=1.18[d];"
            f"[m][d]amix=inputs=2:duration=shortest:normalize=0,alimiter=limit=0.95[out]"
        )
        res = subprocess.run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", music_path, "-i", dlg_wav,
            "-filter_complex", fc, "-map", "[out]", "-ar", "44100", "-ac", "2", MIXED_AUDIO
        ], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg audio mix failed ({res.returncode}):\n{res.stderr.decode(errors='ignore')}")
    else:
        subprocess.run([
            "ffmpeg", "-y", "-i", dlg_wav, "-ar", "44100", "-ac", "2", MIXED_AUDIO
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Load Vajra City cyberpunk backgrounds & ALL available superhero sprites
    bg1 = Image.open(os.path.join(ASSETS_DIR, "bg1.png")).convert("RGB")
    bg2_path = os.path.join(ASSETS_DIR, "bg2.png")
    bg2 = Image.open(bg2_path).convert("RGB") if os.path.exists(bg2_path) else bg1
    sprites = load_character_sprites(is_shorts)
    print(f"Loaded character sprites: {sorted(sprites.keys())}")

    f_title = ImageFont.truetype(pick_font(FONT_SERIF_CANDIDATES), 80 if is_shorts else 62)
    f_subt = ImageFont.truetype(pick_font(FONT_SANS_BOLD_CANDIDATES), 38 if is_shorts else 28)
    f_sub = ImageFont.truetype(pick_font(FONT_SANS_BOLD_CANDIDATES), 40 if is_shorts else 28)
    f_spk = ImageFont.truetype(pick_font(FONT_SANS_BOLD_CANDIDATES), 28 if is_shorts else 20)
    f_badge = ImageFont.truetype(pick_font(FONT_SANS_BOLD_CANDIDATES), 30 if is_shorts else 22)

    rng = random.Random(2099)
    rain = [{
        "x": rng.uniform(0, W + 260),
        "y": rng.uniform(-H, H),
        "len": rng.uniform(28, 56),
        "spd": rng.uniform(950, 1450),
        "alpha": rng.randint(45, 110),
    } for _ in range(95)]
    sparks = [{
        "x": rng.uniform(20, W - 20),
        "y": rng.uniform(20, H - 20),
        "r": rng.uniform(2, 5),
        "vy": rng.uniform(-90, -35),
        "color": rng.choice([(56, 226, 236), (30, 144, 255), (175, 92, 255), (255, 140, 45)]),
        "phase": rng.uniform(0, math.tau),
    } for _ in range(38)]

    proc = subprocess.Popen([
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
        "-pix_fmt", "yuv420p", RAW_VIDEO
    ], stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    # Track the active pair shown on screen (left hero + right opponent/ally)
    left_spk = "VOLT-PRIME" if "VOLT-PRIME" in sprites else next((k for k, v in sprites.items() if v["meta"]["side"] == "left"), None)
    right_spk = "KAAL-LORD" if "KAAL-LORD" in sprites else next((k for k, v in sprites.items() if v["meta"]["side"] == "right"), None)

    mid_t = DURATION * 0.48
    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        amp = float(env[fi])

        # Subtle camera shake when speaking loudly (especially KAAL-LORD or loud peaks)
        shake_x = int(math.sin(t * 48) * 5 * max(0, amp - 0.55))
        shake_y = int(math.cos(t * 42) * 4 * max(0, amp - 0.55))

        # Dynamic slow zoom & Vajra City -> Power Core crossfade
        scale = 1.03 + 0.08 * ease_in_out(t / DURATION)
        if t < mid_t - 0.7:
            canvas = fit_cover(bg1, W, H, scale).convert("RGBA")
        elif t < mid_t + 0.7:
            k = ease_in_out((t - (mid_t - 0.7)) / 1.4)
            canvas = Image.blend(
                fit_cover(bg1, W, H, scale),
                fit_cover(bg2, W, H, scale), k
            ).convert("RGBA")
        else:
            canvas = fit_cover(bg2, W, H, scale).convert("RGBA")

        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)

        # Diagonal cyberpunk neon rain
        for r in rain:
            rx = (r["x"] - t * r["spd"] * 0.14) % (W + 260) - 130
            ry = (r["y"] + t * r["spd"]) % (H + 80) - 40
            od.line((rx, ry, rx - r["len"] * 0.14, ry + r["len"]),
                    fill=(170, 225, 255, r["alpha"]), width=2)

        # Occasional dramatic sky lightning flashes
        flash_seed = int(t * 3.5)
        if flash_seed % 11 == 0 and (t * 3.5 - flash_seed) < 0.22:
            b_rng = random.Random(flash_seed * 97)
            bolt_col = b_rng.choice([(180, 120, 255, 220), (80, 230, 255, 220)])
            bx = b_rng.uniform(W * 0.18, W * 0.82)
            draw_lightning_bolt(od, bx, 0, bx + b_rng.uniform(-90, 90), H * 0.42, bolt_col, b_rng, width=4)
            od.rectangle((0, 0, W, H), fill=(120, 175, 255, 24))

        # Active dialogue line
        active_spk, active_txt, sub_alpha = None, None, 0.0
        for s, e, spk, txt in timeline:
            if s <= t <= e:
                active_spk, active_txt = spk, txt
                sub_alpha = max(0.0, min(1.0, (t - s) / 0.18, (e - t) / 0.18))
                break

        # Swap active hero/opponent smoothly into view based on who is speaking
        if active_spk in sprites:
            if CHARACTER_META[active_spk]["side"] == "left":
                left_spk = active_spk
            else:
                right_spk = active_spk

        # Draw active characters (dim inactive, bright glowing active)
        enter = ease_out_cubic((t - 0.8) / 1.0) if t >= 0.8 else 0.0
        if enter > 0:
            base_y = (1540 if is_shorts else 675) + shake_y
            drift = ease_in_out(t / DURATION)
            left_x = (275 + 45 * drift - (1 - enter) * 320) + shake_x
            right_x = (805 - 45 * drift + (1 - enter) * 320) + shake_x

            slots = [(left_spk, left_x, True), (right_spk, right_x, False)]
            # Render inactive first, active speaker on top!
            slots.sort(key=lambda s: 1 if s[0] == active_spk else 0)
            for name, x_pos, is_left in slots:
                if not name or name not in sprites:
                    continue
                sp = sprites[name]
                is_active = (name == active_spk)
                bob = math.sin(t * 2.6 + (0.0 if is_left else 1.4)) * 5 - (amp * 14 if is_active else 0)
                tilt = math.sin(t * 1.5 + (0.0 if is_left else 0.9)) * 0.9
                if is_active:
                    tilt += (1 if is_left else -1) * (math.sin(t * 8.5) * amp * 2.0)

                if is_active:
                    g = sp["glow"].rotate(tilt, resample=Image.BICUBIC, expand=True)
                    canvas.alpha_composite(g, (int(x_pos - g.width / 2), int(base_y - g.height + 16 + bob)))

                img = sp["img"]
                if not is_active and active_spk:
                    # Slightly dim non-speaker for cinematic focus
                    arr = np.array(img, dtype=np.float32)
                    arr[:, :, :3] *= 0.62
                    img = Image.fromarray(arr.astype(np.uint8), "RGBA")
                ri = img.rotate(tilt, resample=Image.BICUBIC, expand=True)
                canvas.alpha_composite(ri, (int(x_pos - ri.width / 2), int(base_y - ri.height + 10 + bob)))

        # Rising neon plasma sparks
        for b in sparks:
            bx = (b["x"] + math.sin(t * 1.6 + b["phase"]) * 22) % W
            by = (b["y"] + t * b["vy"]) % H
            ba = int(175 * (0.45 + 0.55 * math.sin(t * 4.5 + b["phase"])))
            r = b["r"]
            od.ellipse((bx - r, by - r, bx + r, by + r), fill=(*b["color"], ba))

        canvas.alpha_composite(overlay)

        # HUD & Devanagari UI Layer
        ui = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ud = ImageDraw.Draw(ui)

        # Persistent sleek top brand pill (after intro card)
        if t >= 2.2 and t < DURATION - 3.2:
            badge_txt = "एस्ट्रा-वर्स  •  @ak_cinemaa"
            bb = ud.textbbox((0, 0), badge_txt, font=f_badge)
            bw = (bb[2] - bb[0]) + 56
            bx0 = (W - bw) / 2
            by0 = 64 if is_shorts else 20
            ud.rounded_rectangle((bx0, by0, bx0 + bw, by0 + 58), radius=29,
                                 fill=(10, 14, 28, 195), outline=(56, 226, 236, 220), width=3)
            ud.text(((W - (bb[2] - bb[0])) / 2, by0 + 8), badge_txt, font=f_badge, fill=(235, 248, 255, 255))

        # Subtle glowing cyan outer border
        if is_shorts:
            ud.rectangle((14, 14, W - 14, H - 14), outline=(56, 226, 236, 90), width=3)

        # Opening cinematic title card
        if t < 2.4:
            ta = ease_out_cubic(t / 0.5) if t < 0.5 else (1.0 if t < 1.7 else 1.0 - ease_in_out((t - 1.7) / 0.7))
            ud.rectangle((0, 0, W, H), fill=(8, 11, 24, int(175 * ta)))
            title = ep.get("title", "ASTRA-VERSE")
            sub = ep.get("subtitle", "")
            tb = ud.textbbox((0, 0), title, font=f_title)
            ud.text(((W - (tb[2] - tb[0])) / 2, H * 0.40), title, font=f_title, fill=(255, 213, 79, int(255 * ta)))
            sb = ud.textbbox((0, 0), sub, font=f_subt)
            ud.text(((W - (sb[2] - sb[0])) / 2, H * 0.47), sub, font=f_subt, fill=(130, 240, 255, int(245 * ta)))

        # Crisp speaker-colored Hindi subtitles
        if active_txt and sub_alpha > 0.02 and t < DURATION - 3.2:
            max_tw = int(W * 0.80)
            wrapped = wrap_hindi_text(ud, active_txt, f_sub, max_tw)
            lh = 56 if is_shorts else 40
            pad_x, pad_y = 36, 22
            lw_max = max(ud.textbbox((0, 0), ln, font=f_sub)[2] for ln in wrapped)
            box_w = lw_max + pad_x * 2
            box_h = len(wrapped) * lh + pad_y * 2
            bx0 = (W - box_w) / 2
            by0 = H - box_h - (190 if is_shorts else 36)
            meta = CHARACTER_META.get(active_spk, CHARACTER_META["VOLT-PRIME"])
            pill_rgb = meta["pill"]
            border_rgb = meta["glow"]
            ud.rounded_rectangle((bx0, by0, bx0 + box_w, by0 + box_h), radius=20,
                                 fill=(10, 14, 28, int(215 * sub_alpha)),
                                 outline=(*border_rgb, int(210 * sub_alpha)), width=3)
            lbl = str(active_spk or "ASTRA-VERSE")
            sb = ud.textbbox((0, 0), lbl, font=f_spk)
            ud.rounded_rectangle((bx0 + 22, by0 - 24, bx0 + 22 + (sb[2] - sb[0]) + 34, by0 + 22),
                                 radius=12, fill=(*pill_rgb, int(248 * sub_alpha)))
            ud.text((bx0 + 39, by0 - 18), lbl, font=f_spk, fill=(255, 252, 245, int(255 * sub_alpha)))
            cy = by0 + pad_y
            for ln in wrapped:
                bb = ud.textbbox((0, 0), ln, font=f_sub)
                ud.text(((W - (bb[2] - bb[0])) / 2, cy), ln, font=f_sub, fill=(255, 250, 242, int(255 * sub_alpha)))
                cy += lh

        # Closing CTA card
        if t >= DURATION - 3.3:
            ea = ease_in_out((t - (DURATION - 3.3)) / 0.9)
            ud.rectangle((0, 0, W, H), fill=(8, 10, 22, int(190 * ea)))
            cl = ep.get("closing_line", "अगला पार्ट जल्द आ रहा है!")
            cb = ud.textbbox((0, 0), cl, font=f_sub)
            ud.text(((W - (cb[2] - cb[0])) / 2, H * 0.44), cl, font=f_sub, fill=(255, 213, 79, int(255 * ea)))
            hd = "@ak_cinemaa  •  ASTRA-VERSE"
            hb = ud.textbbox((0, 0), hd, font=f_badge)
            ud.text(((W - (hb[2] - hb[0])) / 2, H * 0.50), hd, font=f_badge, fill=(100, 232, 248, int(240 * ea)))

        if t > DURATION - 0.8:
            fa = ease_in_out((t - (DURATION - 0.8)) / 0.8)
            ud.rectangle((0, 0, W, H), fill=(6, 8, 16, int(255 * fa)))

        canvas.alpha_composite(ui)
        proc.stdin.write(canvas.convert("RGB").tobytes())

    proc.stdin.close()
    stderr = proc.stderr.read().decode(errors="ignore")
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(stderr)

    subprocess.run([
        "ffmpeg", "-y", "-i", RAW_VIDEO, "-i", MIXED_AUDIO,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", OUTPUT_MP4
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"DONE: {OUTPUT_MP4}")


if __name__ == "__main__":
    main()
