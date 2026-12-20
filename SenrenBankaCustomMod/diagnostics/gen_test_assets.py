#!/usr/bin/env python3
"""Generate external image/audio compatibility test samples and Phase 3 Demo assets."""

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FFMPEG = r"D:\Tools\FFmpeg\bin\ffmpeg.exe"
ASSETS = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\assets")
IMG_TEST = ASSETS / "ui" / "compat_test"
AUD_TEST = ASSETS / "audio" / "compat_test"
BG_DIR = ASSETS / "backgrounds"
CH_DIR = ASSETS / "characters"
AUD_DIR = ASSETS / "audio"

for d in (IMG_TEST, AUD_TEST, BG_DIR, CH_DIR, AUD_DIR):
    d.mkdir(parents=True, exist_ok=True)


def run_ff(args):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args], check=True)


def gen_test_images():
    # 1. RGB 256x256 PNG
    rgb = Image.new("RGB", (256, 256), (48, 84, 140))
    d = ImageDraw.Draw(rgb)
    d.rectangle([24, 24, 232, 232], fill=(220, 140, 120), outline=(255, 255, 255), width=4)
    d.ellipse([80, 80, 176, 176], fill=(255, 230, 180))
    rgb.save(IMG_TEST / "test_rgb.png", "PNG")

    # 2. RGBA 256x256 PNG with exact probe pixels:
    #    (10,10) = transparent (alpha=0)
    #    (140,10) = semi-transparent red (255,0,0,128)
    #    (10,140) = opaque green (0,255,0,255)
    rgba = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(rgba)
    d.rectangle([120, 0, 255, 120], fill=(255, 0, 0, 128))
    d.rectangle([0, 120, 120, 255], fill=(0, 255, 0, 255))
    d.ellipse([130, 130, 240, 240], fill=(60, 160, 255, 200))
    rgba.save(IMG_TEST / "test_rgba.png", "PNG")

    # 3. Full HD 1920x1080 PNG
    hd = Image.new("RGB", (1920, 1080), (32, 32, 64))
    arr = np.zeros((1080, 1920, 3), dtype=np.uint8)
    ys = np.linspace(0, 1, 1080)[:, None]
    arr[:, :, 0] = (30 + 180 * ys).astype(np.uint8)
    arr[:, :, 1] = (40 + 80 * ys).astype(np.uint8)
    arr[:, :, 2] = (90 + 70 * (1 - ys)).astype(np.uint8)
    Image.fromarray(arr, "RGB").save(IMG_TEST / "test_hd_1920x1080.png", "PNG")

    # 4. Baseline JPEG
    rgb.save(IMG_TEST / "test_baseline.jpg", "JPEG", quality=90, progressive=False, subsampling="4:2:0")

    # 5. Progressive JPEG
    rgb.save(IMG_TEST / "test_progressive.jpg", "JPEG", quality=90, progressive=True, subsampling="4:2:0")

    # 6. Lossy WebP
    rgb.save(IMG_TEST / "test_lossy.webp", "WEBP", quality=85, lossless=False)

    # 7. Lossless RGBA WebP
    rgba.save(IMG_TEST / "test_lossless_rgba.webp", "WEBP", lossless=True)
    print("Generated 7 test images in", IMG_TEST)


def write_wav_pcm16(path: Path, samples: np.ndarray, sr: int):
    s = np.clip(samples, -1.0, 1.0)
    data = (s * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data.tobytes())


def gen_sine_chord(sr: int, duration: float = 1.5) -> np.ndarray:
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    env = np.minimum(t / 0.05, 1.0) * np.minimum((duration - t) / 0.15, 1.0)
    sig = 0.25 * (
        np.sin(2 * np.pi * 440.0 * t)
        + 0.7 * np.sin(2 * np.pi * 554.37 * t)
        + 0.5 * np.sin(2 * np.pi * 659.25 * t)
    ) * env
    return np.stack([sig, sig], axis=-1)


def gen_test_audio():
    s44 = gen_sine_chord(44100, 1.5)
    s48 = gen_sine_chord(48000, 1.5)

    p_wav44 = AUD_TEST / "test_pcm16_44k.wav"
    p_wav48 = AUD_TEST / "test_pcm16_48k.wav"
    write_wav_pcm16(p_wav44, s44, 44100)
    write_wav_pcm16(p_wav48, s48, 48000)

    # PCM 24-bit 48kHz
    run_ff(["-i", str(p_wav48), "-c:a", "pcm_s24le", str(AUD_TEST / "test_pcm24_48k.wav")])
    # Ogg Vorbis 44.1k & 48k
    run_ff(["-i", str(p_wav44), "-c:a", "libvorbis", "-q:a", "4", str(AUD_TEST / "test_vorbis_44k.ogg")])
    run_ff(["-i", str(p_wav48), "-c:a", "libvorbis", "-q:a", "4", str(AUD_TEST / "test_vorbis_48k.ogg")])
    # Ogg Opus 48k
    run_ff(["-i", str(p_wav48), "-c:a", "libopus", "-b:a", "96k", str(AUD_TEST / "test_opus_48k.opus")])
    # MP3 44.1k & 48k
    run_ff(["-i", str(p_wav44), "-c:a", "libmp3lame", "-b:a", "128k", str(AUD_TEST / "test_mp3_44k.mp3")])
    run_ff(["-i", str(p_wav48), "-c:a", "libmp3lame", "-b:a", "128k", str(AUD_TEST / "test_mp3_48k.mp3")])
    print("Generated 8 test audio files in", AUD_TEST)


def gen_demo_assets():
    # 1. Demo Background: 1920x1080 stylized dusk Japanese shrine garden with torii & sakura petals
    w, h = 1920, 1080
    ys = np.linspace(0, 1, h)[:, None]
    xs = np.linspace(0, 1, w)[None, :]
    r = np.clip(45 + 210 * np.power(ys, 0.9) + 30 * np.exp(-((xs - 0.5) ** 2) / 0.08), 0, 255)
    g = np.clip(30 + 115 * np.power(ys, 1.35) + 45 * np.exp(-((ys - 0.62) ** 2) / 0.03) * np.exp(-((xs - 0.5) ** 2) / 0.12), 0, 255)
    b = np.clip(85 + 75 * (1 - ys) + 25 * np.sin(xs * math.pi), 0, 255)
    sky = np.stack([r, g, b], axis=-1).astype(np.uint8)
    bg = Image.fromarray(sky, "RGB")
    d = ImageDraw.Draw(bg, "RGBA")

    # Setting sun halo
    d.ellipse([760, 390, 1160, 790], fill=(255, 224, 175, 110))
    d.ellipse([830, 460, 1090, 720], fill=(255, 240, 200, 200))

    # Distant mountains
    d.polygon([(0, 760), (260, 560), (580, 680), (920, 540), (1320, 650), (1640, 520), (1920, 680), (1920, 1080), (0, 1080)], fill=(58, 38, 72, 230))
    d.polygon([(0, 820), (350, 690), (740, 780), (1180, 670), (1560, 760), (1920, 710), (1920, 1080), (0, 1080)], fill=(40, 26, 52, 245))

    # Torii gate silhouette
    torii_col = (165, 38, 42, 255)
    torii_dark = (105, 22, 28, 255)
    # Pillars
    d.rectangle([760, 470, 796, 980], fill=torii_col)
    d.rectangle([1124, 470, 1160, 980], fill=torii_col)
    # Lower beam (nuki)
    d.rectangle([680, 540, 1240, 574], fill=torii_col)
    # Upper beam (kasagi)
    d.polygon([(620, 435), (960, 460), (1300, 435), (1290, 478), (960, 495), (630, 478)], fill=torii_dark)
    d.polygon([(640, 455), (960, 478), (1280, 455), (1276, 488), (960, 505), (644, 488)], fill=torii_col)
    # Center tablet
    d.rectangle([940, 495, 980, 545], fill=torii_dark)

    # Stone path & lantern glow
    d.polygon([(0, 940), (1920, 940), (1920, 1080), (0, 1080)], fill=(32, 22, 42, 255))
    d.polygon([(840, 940), (1080, 940), (1360, 1080), (560, 1080)], fill=(68, 56, 78, 255))

    # Falling sakura petals
    rng = np.random.default_rng(42)
    for _ in range(95):
        px = int(rng.integers(20, w - 20))
        py = int(rng.integers(20, h - 120))
        ps = int(rng.integers(6, 15))
        pa = int(rng.integers(120, 230))
        d.ellipse([px, py, px + ps, py + int(ps * 0.65)], fill=(255, 200, 220, pa))

    bg.save(BG_DIR / "demo_bg.png", "PNG")

    # 2. Demo Character: 640x960 RGBA transparent anime-style silhouette/emblem sprite
    cw, ch = 640, 960
    chara = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dc = ImageDraw.Draw(chara)

    # Flowing hair back
    dc.polygon([(210, 230), (150, 560), (200, 740), (440, 740), (490, 560), (430, 230)], fill=(58, 36, 78, 255))
    # Shrine-maiden inspired hakama & haori (clearly distinct custom placeholder)
    dc.polygon([(220, 420), (145, 920), (495, 920), (420, 420)], fill=(196, 54, 72, 255))
    dc.polygon([(215, 360), (160, 560), (245, 585), (275, 440), (365, 440), (395, 585), (480, 560), (425, 360)], fill=(248, 244, 248, 255))
    # Sash / obi
    dc.rectangle([235, 515, 405, 565], fill=(240, 190, 92, 255))
    dc.polygon([(295, 370), (320, 455), (345, 370)], fill=(255, 230, 210, 255))
    # Red collar ribbon
    dc.polygon([(285, 415), (320, 445), (290, 470)], fill=(210, 52, 68, 255))
    dc.polygon([(355, 415), (320, 445), (350, 470)], fill=(210, 52, 68, 255))
    # Face & neck
    dc.rectangle([296, 330, 344, 385], fill=(255, 228, 208, 255))
    dc.ellipse([232, 165, 408, 350], fill=(255, 232, 214, 255))
    # Soft blush
    dc.ellipse([248, 274, 282, 292], fill=(255, 165, 175, 145))
    dc.ellipse([358, 274, 392, 292], fill=(255, 165, 175, 145))
    # Expressive eyes
    dc.ellipse([262, 238, 296, 276], fill=(102, 48, 128, 255))
    dc.ellipse([344, 238, 378, 276], fill=(102, 48, 128, 255))
    dc.ellipse([272, 244, 286, 258], fill=(255, 255, 255, 240))
    dc.ellipse([354, 244, 368, 258], fill=(255, 255, 255, 240))
    # Gentle smile
    dc.arc([298, 290, 342, 318], start=15, end=165, fill=(180, 82, 92, 255), width=4)
    # Hair bangs & sakura hair ornament
    dc.pieslice([205, 125, 435, 310], start=180, end=360, fill=(72, 46, 96, 255))
    dc.polygon([(220, 215), (255, 250), (280, 205), (315, 248), (355, 208), (385, 248), (420, 210), (410, 175), (230, 175)], fill=(72, 46, 96, 255))
    # Sakura ornament
    for ang in range(0, 360, 72):
        rad = math.radians(ang)
        ox = 392 + int(16 * math.cos(rad))
        oy = 192 + int(16 * math.sin(rad))
        dc.ellipse([ox - 10, oy - 10, ox + 10, oy + 10], fill=(255, 185, 210, 255))
    dc.ellipse([384, 184, 400, 200], fill=(255, 232, 120, 255))
    # Subtle outer outline glow badge
    dc.rounded_rectangle([180, 900, 460, 946], radius=16, fill=(28, 20, 42, 195), outline=(245, 200, 120, 230), width=2)
    dc.text((238, 916), "CUSTOM SPRITE DEMO", fill=(255, 244, 220, 255))
    chara.save(CH_DIR / "demo_chara.png", "PNG")

    # 3. Demo BGM: gentle pentatonic Japanese-inspired loop (~6s, 48kHz Ogg Vorbis)
    sr = 48000
    notes = [
        (523.25, 0.0, 0.75), (587.33, 0.75, 0.75), (659.25, 1.5, 0.75), (783.99, 2.25, 0.75),
        (880.00, 3.0, 0.75), (783.99, 3.75, 0.75), (659.25, 4.5, 0.75), (587.33, 5.25, 0.75),
    ]
    dur = 6.0
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    mix = np.zeros_like(t)
    for freq, start, length in notes:
        mask = (t >= start) & (t < start + length + 0.4)
        lt = t[mask] - start
        env = np.minimum(lt / 0.04, 1.0) * np.exp(-lt * 2.8)
        mix[mask] += 0.18 * (np.sin(2 * np.pi * freq * lt) + 0.35 * np.sin(2 * np.pi * freq * 2 * lt)) * env
    # Soft drone pad
    mix += 0.05 * np.sin(2 * np.pi * 261.63 * t)
    stereo = np.stack([mix, mix * 0.96], axis=-1)
    tmp_wav = AUD_DIR / "_tmp_bgm.wav"
    write_wav_pcm16(tmp_wav, stereo, sr)
    run_ff(["-i", str(tmp_wav), "-c:a", "libvorbis", "-q:a", "4", str(AUD_DIR / "demo_bgm.ogg")])
    tmp_wav.unlink(missing_ok=True)

    # 4. Demo SE: crisp wind-chime bell (48kHz 16-bit WAV)
    se_dur = 0.85
    ts = np.linspace(0, se_dur, int(sr * se_dur), endpoint=False)
    se_env = np.exp(-ts * 4.5) * np.minimum(ts / 0.005, 1.0)
    se_sig = 0.32 * (
        np.sin(2 * np.pi * 1760.0 * ts)
        + 0.45 * np.sin(2 * np.pi * 2637.0 * ts)
        + 0.25 * np.sin(2 * np.pi * 3520.0 * ts)
    ) * se_env
    write_wav_pcm16(AUD_DIR / "demo_se.wav", np.stack([se_sig, se_sig], axis=-1), sr)
    print("Generated 4 Demo assets (demo_bg.png, demo_chara.png, demo_bgm.ogg, demo_se.wav)")


if __name__ == "__main__":
    gen_test_images()
    gen_test_audio()
    gen_demo_assets()
