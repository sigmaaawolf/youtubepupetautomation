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
# Config & Paths
# ---------------------------------------------------------
EPISODE_JSON = os.environ.get("EPISODE_JSON", "episodes/episode.json")
ASSETS_DIR = "assets"
BUILD_DIR = "build"
os.makedirs(BUILD_DIR, exist_ok=True)

OUTPUT_MP4 = os.path.join(BUILD_DIR, "output.mp4")
RAW_VIDEO = os.path.join(BUILD_DIR, "video_no_audio.mp4")
MIXED_AUDIO = os.path.join(BUILD_DIR, "mixed_audio.wav")

# Fonts installed via apt (fonts-noto-core) in GitHub Actions Ubuntu
FONT_SERIF_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
]
FONT_SANS_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
]
FONT_SANS_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
]

def pick_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    # Fallback: search system fonts for any Devanagari TTF/OTF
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

# Free neural Hindi voices via edge-tts
VOICE_MAP = {
    "VOLT-PRIME": "hi-IN-MadhurNeural",
    "AGNI-KNIGHT": "hi-IN-MadhurNeural",
    "KAAL-LORD": "hi-IN-MadhurNeural",
    "TARA-X": "hi-IN-SwaraNeural",
}

def crop_to_alpha_bbox(img):
    arr = np.array(img)
    ys, xs = np.where(arr[:, :, 3] > 15)
    pad = 8
    return img.crop((
        max(0, xs.min() - pad),
        max(0, ys.min() - pad),
        min(img.width, xs.max() + pad),
        min(img.height, ys.max() + pad),
    ))

def make_glow(img, color=(255, 210, 125), radius=16):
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

def draw_heart(draw, cx, cy, size, fill):
    pts = []
    for deg in range(0, 360, 12):
        rad = math.radians(deg)
        x = 16 * (math.sin(rad) ** 3)
        y = -(13 * math.cos(rad) - 5 * math.cos(2 * rad) - 2 * math.cos(3 * rad) - math.cos(4 * rad))
        pts.append((cx + x * size / 16.0, cy + y * size / 16.0))
    draw.polygon(pts, fill=fill)

async def synthesize_lines(lines):
    if not HAS_EDGE_TTS:
        raise RuntimeError("edge-tts is not installed. Run: pip install edge-tts")
    audio_parts = []
    for idx, item in enumerate(lines):
        spk = item["speaker"]
        text = item["text"]
        voice = VOICE_MAP.get(spk, "hi-IN-SwaraNeural")
        mp3_path = os.path.join(BUILD_DIR, f"line_{idx:02d}.mp3")
        wav_path = os.path.join(BUILD_DIR, f"line_{idx:02d}.wav")
        last_err = None
        for attempt in range(1, 4):
            try:
                communicate = edge_tts.Communicate(text, voice, rate="-6%")
                await communicate.save(mp3_path)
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

def build_dialogue_and_timeline(audio_parts, intro_pad=2.2, gap=0.45):
    sr = 24000
    silence_intro = np.zeros(int(intro_pad * sr), dtype=np.int16)
    silence_gap = np.zeros(int(gap * sr), dtype=np.int16)
    chunks = [silence_intro]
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
    chunks.append(np.zeros(int(3.5 * sr), dtype=np.int16))  # outro card hold
    # Guarantee minimum 60.5 seconds duration for every daily video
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

def main():
    with open(EPISODE_JSON, "r", encoding="utf-8") as f:
        ep = json.load(f)

    is_shorts = ep.get("format", "shorts") == "shorts"
    W, H = (1080, 1920) if is_shorts else (1280, 720)
    FPS = 30

    print("Generating Hindi voices with edge-tts...")
    audio_parts = asyncio.run(synthesize_lines(ep["lines"]))
    dlg_wav, timeline, DURATION, wave_f32, sr = build_dialogue_and_timeline(audio_parts)
    TOTAL_FRAMES = int(DURATION * FPS)
    print(f"Total video duration: {DURATION:.2f}s ({TOTAL_FRAMES} frames, {W}x{H})")

    # Compute speech envelope for audio-reactive puppet bob
    env = np.zeros(TOTAL_FRAMES, dtype=np.float32)
    win = int(sr / FPS)
    for fi in range(TOTAL_FRAMES):
        i0 = fi * win
        if i0 + win < len(wave_f32):
            env[fi] = np.sqrt(np.mean(wave_f32[i0:i0 + win] ** 2))
    peak = np.percentile(env[env > 0.005], 95) if np.any(env > 0.005) else 1.0
    env = np.clip(env / max(peak, 1e-5), 0.0, 1.0)

    # Mix optional background music if assets/music.mp3 or assets/music.wav exists
    music_path = None
    for cand in ["music.mp3", "music.wav", "music.m4a"]:
        p = os.path.join(ASSETS_DIR, cand)
        if os.path.exists(p):
            music_path = p
            break
    if music_path:
        fc = (
            f"[0:a]atrim=0:{DURATION:.3f},asetpts=PTS-STARTPTS,volume=0.18,"
            f"afade=t=in:st=0:d=1.2,afade=t=out:st={max(0, DURATION-2.5):.3f}:d=2.5[m];"
            f"[1:a]volume=1.15[d];"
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

    # Load assets
    bg1 = Image.open(os.path.join(ASSETS_DIR, "bg1.png")).convert("RGB")
    bg2_path = os.path.join(ASSETS_DIR, "bg2.png")
    bg2 = Image.open(bg2_path).convert("RGB") if os.path.exists(bg2_path) else bg1

    left_path = os.path.join(ASSETS_DIR, "acharya.png")
    right_path = os.path.join(ASSETS_DIR, "shishya.png")
    if os.path.exists(left_path):
        rohan_raw = crop_to_alpha_bbox(Image.open(left_path).convert("RGBA"))
    elif os.path.exists(right_path):
        rohan_raw = crop_to_alpha_bbox(Image.open(right_path).convert("RGBA"))
    else:
        rohan_raw = Image.new("RGBA", (400, 600), (0, 0, 0, 0))
    if os.path.exists(right_path):
        meera_raw = crop_to_alpha_bbox(Image.open(right_path).convert("RGBA"))
    else:
        meera_raw = Image.new("RGBA", (400, 600), (0, 0, 0, 0))

    r_h = 740 if is_shorts else 435
    m_h = 820 if is_shorts else 495
    rohan_img = rohan_raw.resize((int(rohan_raw.width * r_h / rohan_raw.height), r_h), Image.LANCZOS)
    meera_img = meera_raw.resize((int(meera_raw.width * m_h / meera_raw.height), m_h), Image.LANCZOS)
    rohan_glow = make_glow(rohan_img, (255, 205, 110), 18)
    meera_glow = make_glow(meera_img, (145, 230, 225), 18)

    f_title = ImageFont.truetype(pick_font(FONT_SERIF_CANDIDATES), 74 if is_shorts else 62)
    f_subt = ImageFont.truetype(pick_font(FONT_SANS_REG_CANDIDATES), 36 if is_shorts else 28)
    f_sub = ImageFont.truetype(pick_font(FONT_SANS_BOLD_CANDIDATES), 40 if is_shorts else 28)
    f_spk = ImageFont.truetype(pick_font(FONT_SANS_BOLD_CANDIDATES), 28 if is_shorts else 20)

    rng = random.Random(42)
    rain = [{"x": rng.uniform(0, W + 200), "y": rng.uniform(-H, H),
             "len": rng.uniform(22, 46), "spd": rng.uniform(600, 920),
             "alpha": rng.randint(45, 100)} for _ in range(90)]
    bokeh = [{"x": rng.uniform(30, W - 30), "y": rng.uniform(30, H - 30),
              "r": rng.uniform(4, 13), "vy": rng.uniform(-22, -8),
              "phase": rng.uniform(0, math.tau)} for _ in range(26)]

    proc = subprocess.Popen([
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
        "-pix_fmt", "yuv420p", RAW_VIDEO
    ], stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    mid_t = DURATION * 0.48
    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        amp = float(env[fi])

        # Background crossfade
        scale = 1.02 + 0.06 * ease_in_out(t / DURATION)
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

        # Rain streaks removed for mythology theme; subtle golden embers instead
        for r in rain[:40]:
            rx = (r["x"] + math.sin(t * 0.8 + r["len"]) * 30) % W
            ry = (r["y"] - t * r["spd"] * 0.08) % H
            er = 2 if r["alpha"] < 75 else 3
            od.ellipse((rx - er, ry - er, rx + er, ry + er),
                       fill=(255, 215, 115, min(140, r["alpha"] + 30)))

        # Active dialogue line
        active_spk, active_txt, sub_alpha = None, None, 0.0
        for s, e, spk, txt in timeline:
            if s <= t <= e:
                active_spk, active_txt = spk, txt
                sub_alpha = max(0.0, min(1.0, (t - s) / 0.22, (e - t) / 0.22))
                break

        # Puppets
        enter = ease_out_cubic((t - 0.9) / 1.4) if t >= 0.9 else 0.0
        if enter > 0:
            close = ease_in_out(t / DURATION)
            if is_shorts:
                rx_pos = 310 + 70 * close - (1 - enter) * 320
                mx_pos = 760 - 70 * close + (1 - enter) * 320
                base_y = 1480
            else:
                rx_pos = 405 + 110 * close - (1 - enter) * 280
                mx_pos = 855 - 110 * close + (1 - enter) * 280
                base_y = 650

            rt = 1.0 if active_spk in ("VOLT-PRIME", "AGNI-KNIGHT", "KAAL-LORD", "Acharya") else 0.0
            mt = 1.0 if active_spk in ("TARA-X", "Shishya", "Anvita") else 0.0
            rbob = math.sin(t * 2.1) * 4 - rt * amp * 16
            mbob = math.sin(t * 2.3 + 1.0) * 4 - mt * amp * 15
            rtilt = math.sin(t * 1.4) * 1.1 + rt * (math.sin(t * 9.0) * amp * 2.5 - 1.4)
            mtilt = math.sin(t * 1.5 + 0.8) * 1.1 - mt * (math.sin(t * 8.8) * amp * 2.4 - 1.4)

            if rt > 0.5:
                gr = rohan_glow.rotate(rtilt, resample=Image.BICUBIC, expand=True)
                canvas.alpha_composite(gr, (int(rx_pos - gr.width / 2), int(base_y - gr.height + 14 + rbob)))
            if mt > 0.5:
                gm = meera_glow.rotate(mtilt, resample=Image.BICUBIC, expand=True)
                canvas.alpha_composite(gm, (int(mx_pos - gm.width / 2), int(base_y - gm.height + 14 + mbob)))

            ri = rohan_img.rotate(rtilt, resample=Image.BICUBIC, expand=True)
            mi = meera_img.rotate(mtilt, resample=Image.BICUBIC, expand=True)
            canvas.alpha_composite(ri, (int(rx_pos - ri.width / 2), int(base_y - ri.height + 10 + rbob)))
            canvas.alpha_composite(mi, (int(mx_pos - mi.width / 2), int(base_y - mi.height + 10 + mbob)))

        # Bokeh
        for b in bokeh:
            bx = (b["x"] + math.sin(t * 0.9 + b["phase"]) * 18) % W
            by = (b["y"] + t * b["vy"]) % H
            ba = int(85 * (0.55 + 0.45 * math.sin(t * 2.2 + b["phase"])))
            r = b["r"]
            od.ellipse((bx - r, by - r, bx + r, by + r), fill=(255, 224, 150, ba))

        canvas.alpha_composite(overlay)

        ui = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ud = ImageDraw.Draw(ui)

        # Opening title card
        if t < 2.5:
            ta = ease_out_cubic(t / 0.6) if t < 0.6 else (1.0 if t < 1.8 else 1.0 - ease_in_out((t - 1.8) / 0.7))
            ud.rectangle((0, 0, W, H), fill=(18, 12, 22, int(135 * ta)))
            title = ep["title"]
            sub = ep.get("subtitle", "")
            tb = ud.textbbox((0, 0), title, font=f_title)
            ud.text(((W - (tb[2] - tb[0])) / 2, H * 0.40), title, font=f_title, fill=(255, 228, 168, int(255 * ta)))
            sb = ud.textbbox((0, 0), sub, font=f_subt)
            ud.text(((W - (sb[2] - sb[0])) / 2, H * 0.47), sub, font=f_subt, fill=(245, 238, 228, int(235 * ta)))

        # Subtitles
        if active_txt and sub_alpha > 0.02 and t < DURATION - 3.4:
            max_tw = int(W * 0.80)
            wrapped = wrap_hindi_text(ud, active_txt, f_sub, max_tw)
            lh = 56 if is_shorts else 40
            pad_x, pad_y = 36, 20
            lw_max = max(ud.textbbox((0, 0), ln, font=f_sub)[2] for ln in wrapped)
            box_w = lw_max + pad_x * 2
            box_h = len(wrapped) * lh + pad_y * 2
            bx0 = (W - box_w) / 2
            by0 = H - box_h - (200 if is_shorts else 36)
            ud.rounded_rectangle((bx0, by0, bx0 + box_w, by0 + box_h), radius=20,
                                 fill=(22, 15, 20, int(185 * sub_alpha)),
                                 outline=(245, 200, 125, int(140 * sub_alpha)), width=2)
            lbl = str(active_spk or "ASTRA-VERSE")
            pc = (56, 158, 162, int(240 * sub_alpha)) if active_spk == "TARA-X" else ((180, 48, 56, int(240 * sub_alpha)) if active_spk == "KAAL-LORD" else (214, 155, 52, int(240 * sub_alpha)))
            sb = ud.textbbox((0, 0), lbl, font=f_spk)
            ud.rounded_rectangle((bx0 + 22, by0 - 22, bx0 + 22 + (sb[2] - sb[0]) + 32, by0 + 22), radius=12, fill=pc)
            ud.text((bx0 + 38, by0 - 18), lbl, font=f_spk, fill=(255, 250, 240, int(255 * sub_alpha)))
            cy = by0 + pad_y
            for ln in wrapped:
                bb = ud.textbbox((0, 0), ln, font=f_sub)
                ud.text(((W - (bb[2] - bb[0])) / 2, cy), ln, font=f_sub, fill=(255, 248, 236, int(255 * sub_alpha)))
                cy += lh

        # Closing card
        if t >= DURATION - 3.6:
            ea = ease_in_out((t - (DURATION - 3.6)) / 1.1)
            ud.rectangle((0, 0, W, H), fill=(18, 11, 20, int(160 * ea)))
            # Golden emblem instead of romantic heart
            cx, cy, r_emb = W / 2, H * 0.41, 28
            ud.ellipse((cx - r_emb, cy - r_emb, cx + r_emb, cy + r_emb), outline=(255, 210, 110, int(240 * ea)), width=4)
            ud.polygon([(cx, cy - r_emb + 4), (cx + r_emb - 4, cy), (cx, cy + r_emb - 4), (cx - r_emb + 4, cy)], fill=(255, 195, 85, int(220 * ea)))
            cl = ep.get("closing_line", ep["title"])
            cb = ud.textbbox((0, 0), cl, font=f_sub)
            ud.text(((W - (cb[2] - cb[0])) / 2, H * 0.45), cl, font=f_sub, fill=(255, 228, 168, int(255 * ea)))

        if t > DURATION - 0.9:
            fa = ease_in_out((t - (DURATION - 0.9)) / 0.9)
            ud.rectangle((0, 0, W, H), fill=(10, 7, 12, int(255 * fa)))

        canvas.alpha_composite(ui)
        proc.stdin.write(canvas.convert("RGB").tobytes())

    proc.stdin.close()
    stderr = proc.stderr.read().decode()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(stderr)

    # Mux audio + video
    subprocess.run([
        "ffmpeg", "-y", "-i", RAW_VIDEO, "-i", MIXED_AUDIO,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", OUTPUT_MP4
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"DONE: {OUTPUT_MP4}")

if __name__ == "__main__":
    main()
