"""Build two Douyin vertical videos with embedded scannable QR codes pointing to
https://wanmwli.github.io/newyear-2027/ (one-tap save to album / local files).

Outputs (keeps dist/ and media/ originals completely clean!):
1. build/douyin_qr_01_greeting.mp4          — 24.50s (19.5s greeting + 5.0s crisp QR tail slate + soft chime outro)
2. build/douyin_qr_02_interactive_suite.mp4 — ~63s (4 showcase scenes + redesigned QR Scene 5 with new edge-tts voice)

Also runs cv2.QRCodeDetector() on frames extracted from the FINAL compressed MP4s
to assert exact decoding of https://wanmwli.github.io/newyear-2027/.
"""

from __future__ import annotations

import asyncio
import math
import subprocess
import wave
from pathlib import Path

import cv2
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
PREVIEW = BUILD / "preview"
FONTS = ROOT / "assets" / "fonts"
FONT_BOLD = FONTS / "NotoSansCJKsc-Bold.otf"
FONT_REG = FONTS / "NotoSansCJKsc-Regular.otf"
BADGE_PNG = BUILD / "gb45438_badge.png"

PUBLIC_URL = "https://wanmwli.github.io/newyear-2027/"
QR_RAW_PNG = BUILD / "public_hub_qr.png"
HD_SRC = DIST / "2027新年祝福-高清竖屏小视频.mp4"

OUT_QR1 = BUILD / "douyin_qr_01_greeting.mp4"
OUT_QR2 = BUILD / "douyin_qr_02_interactive_suite.mp4"

W, H = 1080, 1920
FPS = 30
SR = 48000
VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "+6%"

# Safe center X (avoids Douyin right icon rail x > 910)
CX = 485


def load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def ensure_badge() -> None:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    f = load_font(FONT_REG, 22)
    text = "含 AI 辅助生成内容"
    bx, by = 42, 168
    tb = draw.textbbox((0, 0), text, font=f)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = 16, 9
    draw.rounded_rectangle(
        (bx, by, bx + tw + pad_x * 2, by + th + pad_y * 2),
        radius=20,
        fill=(10, 8, 22, 142),
        outline=(255, 224, 150, 118),
        width=2,
    )
    draw.text((bx + pad_x, by + pad_y - tb[1]), text, font=f, fill=(255, 240, 206, 236))
    BADGE_PNG.parent.mkdir(parents=True, exist_ok=True)
    img.save(BADGE_PNG, format="PNG")


def generate_public_qr() -> None:
    """Generate high-error-correction QR PNG via ffmpeg qrencodesrc using textfile=."""
    url_file = BUILD / "public_hub_url.txt"
    url_file.write_text(PUBLIC_URL, encoding="ascii")
    tf_escaped = str(url_file).replace("\\", "/").replace(":", "\\:")
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"qrencodesrc=textfile='{tf_escaped}':level=H:qrcode_width=480:padded_qrcode_width=528:fc=0x1a0f2e:bc=0xffffff",
        "-frames:v", "1",
        str(QR_RAW_PNG),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg qrencodesrc failed:\n{res.stderr}")
    # Sanity decode raw QR
    det = cv2.QRCodeDetector()
    val, _, _ = det.detectAndDecode(cv2.imread(str(QR_RAW_PNG)))
    assert val == PUBLIC_URL, f"Raw QR decode mismatch: {val!r}"
    print(f"Public QR generated & verified: {QR_RAW_PNG} -> {val}")


def make_gradient_bg() -> Image.Image:
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    t = np.linspace(0.0, 1.0, H)[:, None]
    r = np.where(t < 0.5, 7 + 19 * (t / 0.5), 26 + 26 * ((t - 0.5) / 0.5))
    g = np.where(t < 0.5, 8 + 4 * (t / 0.5), 12 + 5 * ((t - 0.5) / 0.5))
    b = np.where(t < 0.5, 22 + 20 * (t / 0.5), 42 - 10 * ((t - 0.5) / 0.5))
    arr[:, :, 0] = r.astype(np.uint8)
    arr[:, :, 1] = g.astype(np.uint8)
    arr[:, :, 2] = b.astype(np.uint8)
    return Image.fromarray(arr, mode="RGB").convert("RGBA")


def build_qr_slate_png(
    out_path: Path,
    badge_text: str,
    title_text: str,
    subtitle_text: str,
    qr_size: int,
    lines: list[str],
) -> None:
    """High-contrast scannable QR card strictly inside Douyin safe zone (x in [45,910], y in [170,1500])."""
    canvas = make_gradient_bg()
    draw = ImageDraw.Draw(canvas)

    # Outer subtle safe-zone frame
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle([38, 162, 926, 1516], radius=36, outline=(255, 217, 125, 58), width=2)
    canvas.alpha_composite(ov)

    # Top-left GB 45438-2025 AI badge
    canvas.alpha_composite(Image.open(BADGE_PNG).convert("RGBA"))

    f_badge = load_font(FONT_BOLD, 24)
    f_title = load_font(FONT_BOLD, 48)
    f_sub = load_font(FONT_REG, 26)
    f_tip = load_font(FONT_BOLD, 27)
    f_step = load_font(FONT_REG, 24)

    # Badge pill
    pill_y = 258
    bt = draw.textbbox((0, 0), badge_text, font=f_badge)
    pw = (bt[2] - bt[0]) + 46
    draw.rounded_rectangle(
        [CX - pw // 2, pill_y - 25, CX + pw // 2, pill_y + 25],
        radius=25,
        fill=(178, 36, 62, 232),
        outline=(255, 224, 145, 238),
        width=2,
    )
    draw.text((CX, pill_y), badge_text, font=f_badge, fill=(255, 242, 200), anchor="mm")

    # Main Title & Subtitle
    draw.text((CX, 344), title_text, font=f_title, fill=(255, 224, 138), anchor="mm")
    draw.text((CX, 404), subtitle_text, font=f_sub, fill=(255, 244, 222), anchor="mm")

    # Large pure-white padded QR card for reliable decoding even after Douyin recompression
    qr_img = Image.open(QR_RAW_PNG).convert("RGB").resize((qr_size, qr_size), Image.NEAREST)
    pad = 36
    qr_top = 468
    box_w = qr_size + pad * 2
    box_x0 = CX - box_w // 2
    # Soft gold shadow
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle(
        [box_x0 - 8, qr_top - 6, box_x0 + box_w + 8, qr_top + box_w + 10],
        radius=36,
        fill=(255, 205, 100, 56),
    )
    canvas.alpha_composite(sh)

    draw.rounded_rectangle(
        [box_x0, qr_top, box_x0 + box_w, qr_top + box_w],
        radius=30,
        fill=(255, 255, 255, 255),
        outline=(255, 217, 125, 255),
        width=5,
    )
    canvas.paste(qr_img, (box_x0 + pad, qr_top + pad))

    # Crisp label bar below QR
    info_top = qr_top + box_w + 38
    panel_x0, panel_x1 = 68, 902
    panel_bot = 1468
    po = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(po)
    pd.rounded_rectangle(
        [panel_x0, info_top, panel_x1, panel_bot],
        radius=26,
        fill=(32, 16, 46, 228),
        outline=(255, 217, 125, 175),
        width=2,
    )
    canvas.alpha_composite(po)

    # First line bold highlighted, remaining lines clean instructions
    avail_h = panel_bot - info_top
    n_lines = len(lines)
    start_y = info_top + avail_h / (n_lines + 1)
    step_y = avail_h / (n_lines + 1)
    for i, ln in enumerate(lines):
        ly = start_y + i * step_y
        if i == 0:
            draw.text((CX, ly), ln, font=f_tip, fill=(255, 224, 138), anchor="mm")
        else:
            draw.text((CX, ly), ln, font=f_step, fill=(255, 246, 228), anchor="mm")

    canvas.convert("RGB").save(out_path, format="PNG")
    print(f"QR slate saved: {out_path}")


def build_tip_banner_png(out_path: Path) -> None:
    """Subtle bottom pill shown at 15.5s-19.5s inside Video 1 reminding viewers to scan at the end."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    text = "结尾扫码直接存相册 / 本地文件 · 无水印转发"
    f = load_font(FONT_BOLD, 28)
    tb = draw.textbbox((0, 0), text, font=f)
    tw = tb[2] - tb[0]
    pw = tw + 56
    ph = 66
    cy = 1378
    draw.rounded_rectangle(
        [CX - pw // 2, cy - ph // 2, CX + pw // 2, cy + ph // 2],
        radius=33,
        fill=(22, 12, 34, 240),
        outline=(255, 224, 145, 232),
        width=2,
    )
    draw.text((CX, cy), text, font=f, fill=(255, 240, 198), anchor="mm")
    img.save(out_path, format="PNG")


def synth_tail_chime_wav(dur_s: float, out_wav: Path) -> None:
    """Warm D-major bell chime chord sustain for the 5.0s QR tail slate."""
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    notes = [
        (0.00, 293.66, 0.22, 1.05),
        (0.08, 440.00, 0.16, 1.15),
        (0.18, 587.33, 0.15, 1.25),
        (0.32, 739.99, 0.11, 1.35),
        (0.55, 880.00, 0.08, 1.50),
    ]
    l = np.zeros(n, dtype=np.float64)
    r = np.zeros(n, dtype=np.float64)
    for off, f, amp, dec in notes:
        i0 = int(off * SR)
        lt = t[: n - i0]
        tone = (
            np.sin(2 * math.pi * f * lt) * np.exp(-lt * dec)
            + 0.35 * np.sin(2 * math.pi * f * 2.0 * lt) * np.exp(-lt * dec * 1.6)
        ) * amp
        na = min(len(lt), int(0.01 * SR))
        tone[:na] *= np.linspace(0, 1, na)
        l[i0:] += tone * 0.96
        r[i0:] += tone * 1.02

    # Soft fade-out last 0.8s
    f0 = max(0, n - int(0.8 * SR))
    l[f0:] *= np.cos(np.linspace(0, math.pi / 2, n - f0))
    r[f0:] *= np.cos(np.linspace(0, math.pi / 2, n - f0))
    stereo = np.stack([l, r], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def build_qr_video_1() -> None:
    print("=== Building QR Video 1 (24.50s: 19.5s greeting + 5.0s scannable QR tail) ===")
    tip_png = BUILD / "qr1_tip_banner.png"
    tail_png = BUILD / "qr1_tail_slate.png"
    tail_mp4 = BUILD / "qr1_tail_seg.mp4"
    tail_wav = BUILD / "qr1_tail_chime.wav"
    part1_mp4 = BUILD / "qr1_part1.mp4"

    build_tip_banner_png(tip_png)
    build_qr_slate_png(
        tail_png,
        badge_text="2027 丁未羊年 · 无水印原版免费下载",
        title_text="扫码直下 · 存相册 / 本地文件",
        subtitle_text="无需翻评论区 · 无需搜索仓库",
        qr_size=500,
        lines=[
            "高清小视频 · 彩信版 · 微信动图 · 互动烟花贺卡",
            "① 截图后用微信「扫一扫」或手机相机扫码打开",
            "② 点「存到相册 / 保存本地文件」，无水印直接发微信短信",
            "③ 也可点「打开互动烟花贺卡」改名字发专属链接",
        ],
    )
    synth_tail_chime_wav(5.0, tail_wav)

    # Part 1: 0.0 -> 19.5s with GB 45438 badge + subtle bottom tip at 15.5-19.5s
    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(HD_SRC),
        "-i", str(BADGE_PNG),
        "-i", str(tip_png),
        "-t", "19.50",
        "-filter_complex",
        "[0:v][1:v]overlay=0:0[v1];[v1][2:v]overlay=0:0:enable='between(t,15.5,19.5)',format=yuv420p[vout]",
        "-map", "[vout]", "-map", "0:a",
        "-af", "afade=t=out:st=18.9:d=0.6",
        "-color_range", "tv",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
        str(part1_mp4),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Part 2: 5.0s static super-sharp QR slate (minimal bitrate, crisp edges for decoding!)
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(tail_png),
        "-i", str(tail_wav),
        "-t", "5.00",
        "-vf", "fade=t=in:st=0:d=0.35,fade=t=out:st=4.65:d=0.35,fps=30,format=yuv420p",
        "-color_range", "tv",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
        "-shortest",
        str(tail_mp4),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cat_list = BUILD / "qr1_cat.txt"
    cat_list.write_text(
        f"file '{part1_mp4.as_posix()}'\nfile '{tail_mp4.as_posix()}'\n",
        encoding="utf-8",
    )
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", str(cat_list),
        "-c", "copy",
        "-movflags", "+faststart",
        str(OUT_QR1),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    mb = OUT_QR1.stat().st_size / (1024 * 1024)
    print(f"QR Video 1 ready: {OUT_QR1} ({mb:.2f} MB)")


async def synth_s5_voice(out_mp3: Path) -> float:
    text = (
        "高清无水印小视频、彩信轻享版、微信动图和四套文案全部打包好了！"
        "不用翻评论区，直接截图扫描屏幕上的二维码，就能一键保存到本地相册或本地文件，"
        "无水印马上转发给家人朋友吧！"
    )
    comm = edge_tts.Communicate(text, VOICE, rate=RATE)
    await comm.save(str(out_mp3))
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(out_mp3)],
        capture_output=True, text=True, check=True,
    )
    return float(res.stdout.strip())


def synth_bg_music(total_dur_s: float, out_wav: Path) -> None:
    n = int(round(total_dur_s * SR))
    buf = np.zeros((n, 2), dtype=np.float64)
    chords = [
        [146.83, 220.00, 293.66, 369.99],
        [123.47, 185.00, 246.94, 293.66],
        [196.00, 246.94, 293.66, 369.99],
        [220.00, 277.18, 329.63, 392.00],
    ]
    bar_s = 3.2
    t_cur = 0.0
    idx = 0
    while t_cur < total_dur_s:
        dur = min(bar_s + 0.4, total_dur_s - t_cur)
        ln = int(dur * SR)
        t = np.arange(ln) / SR
        sl = np.zeros(ln)
        sr = np.zeros(ln)
        for j, f in enumerate(chords[idx % len(chords)]):
            sl += np.sin(2 * math.pi * f * t) * 0.25
            sr += np.sin(2 * math.pi * f * (1.002 if j % 2 else 0.998) * t) * 0.25
        env = np.sin(np.linspace(0, math.pi, ln)) ** 1.15
        i0 = int(t_cur * SR)
        m = min(ln, n - i0)
        buf[i0:i0 + m, 0] += sl[:m] * env[:m] * 0.085
        buf[i0:i0 + m, 1] += sr[:m] * env[:m] * 0.085
        t_cur += bar_s
        idx += 1

    notes = [293.66, 369.99, 440.00, 587.33, 659.25, 587.33, 440.00, 369.99]
    for k in range(int(total_dur_s / 0.52)):
        ts = k * 0.52
        f = notes[k % len(notes)]
        ln = int(min(1.1, total_dur_s - ts) * SR)
        if ln <= 10:
            break
        t = np.arange(ln) / SR
        plk = (np.sin(2 * math.pi * f * t) * np.exp(-t * 3.8) + 0.25 * np.sin(4 * math.pi * f * t) * np.exp(-t * 7.5)) * 0.055
        na = min(ln, int(0.003 * SR))
        plk[:na] *= np.linspace(0, 1, na)
        i0 = int(ts * SR)
        pan = math.sin(k * 0.7) * 0.35
        buf[i0:i0 + ln, 0] += plk * (1.0 - max(0, pan) * 0.4)
        buf[i0:i0 + ln, 1] += plk * (1.0 + min(0, pan) * 0.4)

    f0 = max(0, n - SR)
    buf[f0:] *= np.linspace(1.0, 0.0, n - f0)[:, None]
    pcm = np.clip(buf * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def build_qr_video_2() -> None:
    print("=== Building QR Video 2 (scenes 1-4 reused + new scannable QR Scene 5) ===")
    s5_png = BUILD / "qr2_slide_5.png"
    s5_mp3 = BUILD / "douyin_audio" / "s5_qr.mp3"
    s5_mp4 = BUILD / "qr2_seg_5.mp4"
    s5_wav = BUILD / "qr2_aud_5.wav"

    build_qr_slate_png(
        s5_png,
        badge_text="开源免费 · 无需翻评论区找链接",
        title_text="截图扫码 · 无水印原版一键存相册",
        subtitle_text="高清视频 · 彩信版 · 微信动图 · 互动贺卡 · 文案",
        qr_size=480,
        lines=[
            "手机扫码即可直接保存 & 转发微信 / 短信",
            "① 截图后用微信「扫一扫」或手机相机扫上方二维码",
            "② 点「存到相册 / 直接转发」或「保存到本地文件」",
            "③ 纯净原版无水印，还可改名生成专属烟花贺卡链接",
        ],
    )

    s5_mp3.parent.mkdir(parents=True, exist_ok=True)
    raw_dur = asyncio.run(synth_s5_voice(s5_mp3))
    seg5_dur = raw_dur + 0.75
    print(f"  New TTS s5_qr: {raw_dur:.2f}s (seg: {seg5_dur:.2f}s)")

    # Keep Scene 5 static (no zoom distortion!) so QR code stays razor-sharp at 100% scale
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(s5_png),
        "-t", f"{seg5_dur:.3f}",
        "-vf", f"fade=t=in:st=0:d=0.30,fade=t=out:st={max(0.1, seg5_dur - 0.35):.2f}:d=0.35,fps={FPS},format=yuv420p",
        "-color_range", "tv",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium",
        str(s5_mp4),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(s5_mp3),
        "-af", f"apad=whole_dur={seg5_dur:.3f}",
        "-ar", str(SR), "-ac", "2",
        str(s5_wav),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Concat existing v2_seg_1..4 + new qr2_seg_5
    v_segs = [BUILD / f"v2_seg_{i}.mp4" for i in range(1, 5)] + [s5_mp4]
    a_segs = [BUILD / f"v2_aud_{i}.wav" for i in range(1, 5)] + [s5_wav]
    for p in v_segs + a_segs:
        assert p.exists(), f"Missing reused segment: {p}"

    v_list = BUILD / "qr2_vlist.txt"
    v_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in v_segs), encoding="utf-8")
    v_cat = BUILD / "qr2_video_cat.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(v_cat)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    a_list = BUILD / "qr2_alist.txt"
    a_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in a_segs), encoding="utf-8")
    a_voice = BUILD / "qr2_voice_cat.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(a_list), "-c", "copy", str(a_voice)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Probe total voice duration for matching BGM
    dur_res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(a_voice)],
        capture_output=True, text=True, check=True,
    )
    total_dur = float(dur_res.stdout.strip())
    a_bgm = BUILD / "qr2_bgm.wav"
    synth_bg_music(total_dur, a_bgm)

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(v_cat),
        "-i", str(a_voice),
        "-i", str(a_bgm),
        "-filter_complex", "[1:a]volume=1.18[v];[2:a]volume=0.35[m];[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
        "-movflags", "+faststart",
        str(OUT_QR2),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    mb = OUT_QR2.stat().st_size / (1024 * 1024)
    print(f"QR Video 2 ready: {OUT_QR2} ({total_dur:.2f}s, {mb:.2f} MB)")


def verify_qr_videos() -> None:
    print("=== Verifying FINAL compressed MP4 specs & real QR decoding ===")
    PREVIEW.mkdir(parents=True, exist_ok=True)
    det = cv2.QRCodeDetector()

    for label, vp in [("QR1", OUT_QR1), ("QR2", OUT_QR2)]:
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,sample_rate,channels",
             "-show_entries", "format=duration", "-of", "compact", str(vp)],
            capture_output=True, text=True, check=True,
        )
        print(f"[{label}] {vp.name}:\n{res.stdout.strip()}")

    # Extract frames from final compressed MP4s
    def grab(src: Path, ts: float, out: Path) -> None:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(src), "-frames:v", "1", str(out)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    f_tip = PREVIEW / "dy_qr1_17.5s.png"
    f_qr1 = PREVIEW / "dy_qr1_22.0s.png"
    f_qr2 = PREVIEW / "dy_qr2_end.png"

    dur2 = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(OUT_QR2)],
        capture_output=True, text=True, check=True,
    ).stdout.strip())

    grab(OUT_QR1, 17.5, f_tip)
    grab(OUT_QR1, 22.0, f_qr1)
    grab(OUT_QR2, max(1.0, dur2 - 4.0), f_qr2)

    for tag, img_path in [("dy_qr1_22.0s.png", f_qr1), ("dy_qr2_end.png", f_qr2)]:
        mat = cv2.imread(str(img_path))
        val, pts, _ = det.detectAndDecode(mat)
        print(f"  QR decode [{tag}] -> {val!r}")
        assert val == PUBLIC_URL, f"QR decode FAILED on compressed frame {tag}: got {val!r}, expected {PUBLIC_URL!r}"

    print("ALL QR VIDEO CHECKS & DECODING PASSED!")


def main() -> None:
    ensure_badge()
    generate_public_qr()
    build_qr_video_1()
    build_qr_video_2()
    verify_qr_videos()


if __name__ == "__main__":
    main()
