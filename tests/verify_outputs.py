"""Automated verification suite + preview frame extraction for newyear-2027."""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
PREVIEW = BUILD / "preview"

HD_MP4 = DIST / "2027新年祝福-高清竖屏小视频.mp4"
MMS_MP4 = DIST / "2027新年祝福-彩信极速版.mp4"
WECHAT_GIF = DIST / "2027新年祝福-微信动图.gif"
CARD_HTML = DIST / "2027新年祝福-手机互动贺卡.html"
QR_PNG = DIST / "扫码下载到手机.png"
SMS_TXT = DIST / "创意短信微信文案.txt"

EDGE_EXE = r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
PW_CORE = r"E:/claudecode/douyin-bot/node_modules/playwright-core"


def ffprobe_json(path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_format", "-show_streams",
        "-of", "json",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def extract_frame(video_path: Path, ts: float, out_png: Path) -> None:
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{ts:.2f}",
        "-i", str(video_path),
        "-frames:v", "1",
        str(out_png),
    ]
    subprocess.run(cmd, capture_output=True, check=True)


def verify_media() -> None:
    print("== 1. Verify HD MP4 ==")
    assert HD_MP4.exists(), f"Missing {HD_MP4}"
    hd_mb = HD_MP4.stat().st_size / (1024 * 1024)
    hd_info = ffprobe_json(HD_MP4)
    v = next(s for s in hd_info["streams"] if s["codec_type"] == "video")
    a = next(s for s in hd_info["streams"] if s["codec_type"] == "audio")
    dur = float(hd_info["format"]["duration"])
    print(f"  HD MP4: {v['width']}x{v['height']} {v['codec_name']} {v['pix_fmt']} r={v['r_frame_rate']} | audio={a['codec_name']} {a['sample_rate']}Hz ch={a['channels']} | dur={dur:.2f}s | {hd_mb:.2f} MB")
    assert v["width"] == 1080 and v["height"] == 1920
    assert v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p"
    assert a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000 and int(a["channels"]) == 2
    assert 19.7 <= dur <= 20.3
    assert 1.5 <= hd_mb <= 14.0, f"Unexpected HD MP4 size: {hd_mb:.2f} MB"

    print("== 2. Verify MMS MP4 ==")
    assert MMS_MP4.exists(), f"Missing {MMS_MP4}"
    mms_mb = MMS_MP4.stat().st_size / (1024 * 1024)
    mms_info = ffprobe_json(MMS_MP4)
    mv = next(s for s in mms_info["streams"] if s["codec_type"] == "video")
    ma = next(s for s in mms_info["streams"] if s["codec_type"] == "audio")
    print(f"  MMS MP4: {mv['width']}x{mv['height']} {mv['codec_name']} {mv['pix_fmt']} | audio={ma['codec_name']} | {mms_mb:.2f} MB")
    assert mv["width"] == 720 and mv["height"] == 1280
    assert mv["codec_name"] == "h264" and mv["pix_fmt"] == "yuv420p"
    assert mms_mb < 2.0, f"MMS MP4 >= 2.0 MB: {mms_mb:.2f} MB"

    print("== 3. Verify WeChat GIF ==")
    assert WECHAT_GIF.exists(), f"Missing {WECHAT_GIF}"
    gif_mb = WECHAT_GIF.stat().st_size / (1024 * 1024)
    g_res = subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,nb_read_frames", "-of", "json", str(WECHAT_GIF)],
        capture_output=True, text=True, check=True,
    )
    g_stream = json.loads(g_res.stdout)["streams"][0]
    n_frames = int(g_stream["nb_read_frames"])
    print(f"  GIF: {g_stream['width']}x{g_stream['height']} frames={n_frames} | {gif_mb:.2f} MB")
    assert n_frames >= 70, f"Too few GIF frames: {n_frames}"
    assert gif_mb < 4.5, f"GIF >= 4.5 MB: {gif_mb:.2f} MB"

    print("== 4. Extract Preview Frames ==")
    PREVIEW.mkdir(parents=True, exist_ok=True)
    for ts in [1.5, 3.4, 6.2, 7.8, 12.5, 13.45, 17.8]:
        out = PREVIEW / f"hd_{ts:.2f}s.png"
        extract_frame(HD_MP4, ts, out)
    for ts in [1.15, 2.75, 4.8]:
        out = PREVIEW / f"gif_{ts:.2f}s.png"
        extract_frame(WECHAT_GIF, ts, out)
    print(f"  Preview frames saved to {PREVIEW}")


def verify_interactive_card() -> None:
    print("== 5. Verify Interactive Mobile HTML Card via Playwright ==")
    assert CARD_HTML.exists(), f"Missing {CARD_HTML}"
    card_url = CARD_HTML.resolve().as_uri()
    preview_dir = str(PREVIEW).replace("\\", "/")

    node_script = f"""
const {{ chromium }} = require({json.dumps(PW_CORE)});
(async () => {{
  const b = await chromium.launch({{
    executablePath: {json.dumps(EDGE_EXE)},
    headless: true,
    args: ['--no-sandbox']
  }});
  const ctx = await b.newContext({{ viewport: {{ width: 390, height: 844 }}, deviceScaleFactor: 2 }});
  const p = await ctx.newPage();
  const errors = [];
  p.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  p.on('console', m => {{ if (m.type() === 'error') errors.push('CONSOLE: ' + m.text()); }});

  await p.goto({json.dumps(card_url)}, {{ waitUntil: 'load' }});
  await p.waitForTimeout(300);
  await p.screenshot({{ path: '{preview_dir}/card_1_intro.png' }});

  // Step 1: Flip 2026 -> 2027
  await p.click('#openFlipBtn');
  await p.waitForTimeout(1200);
  await p.screenshot({{ path: '{preview_dir}/card_2_ticket.png' }});

  // Step 2: Tear ticket -> fireworks playground
  await p.click('#tearBtn');
  await p.waitForTimeout(1550);
  await p.screenshot({{ path: '{preview_dir}/card_3_play.png' }});

  // Step 3: Draw fortune
  await p.click('#fortuneBtn');
  await p.waitForTimeout(950);
  const ftName = await p.textContent('#ftName');
  console.log('Fortune drawn:', ftName);

  // Step 4: Customize & generate PNG poster
  await p.click('#ftToPosterBtn');
  await p.waitForTimeout(250);
  await p.fill('#inTo', '挚友');
  await p.click('#genPosterBtn');
  await p.waitForTimeout(350);
  const src = await p.getAttribute('#posterImg', 'src');
  if (!src || !src.startsWith('data:image/png;base64,')) {{
    throw new Error('Poster PNG data URL missing!');
  }}
  console.log('Poster PNG data URL length:', src.length);
  await p.screenshot({{ path: '{preview_dir}/card_4_poster_modal.png' }});

  if (errors.length > 0) {{
    throw new Error('Browser errors detected: ' + errors.join(' | '));
  }}
  await b.close();
  console.log('HTML CARD E2E PASSED (0 errors)');
}})().catch(err => {{ console.error(err); process.exit(1); }});
"""
    res = subprocess.run(["node", "-e", node_script], capture_output=True, text=True, check=False)
    print(res.stdout.strip())
    if res.returncode != 0:
        print(res.stderr, file=sys.stderr)
        raise SystemExit(1)


def verify_phone_hub() -> None:
    print("== 6. Verify LAN Phone Download Hub ==")
    import time
    proc = None
    try:
        urllib.request.urlopen("http://127.0.0.1:8799/api/health", timeout=1)
    except Exception:
        # Start an ephemeral instance inside verification if not already alive
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "src" / "serve_for_phone.py")],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(30):
            try:
                urllib.request.urlopen("http://127.0.0.1:8799/api/health", timeout=0.5)
                break
            except Exception:
                time.sleep(0.15)
    try:
        # Check health locally
        with urllib.request.urlopen("http://127.0.0.1:8799/api/health", timeout=3) as r:
            data = json.loads(r.read().decode("utf-8"))
            print(f"  /api/health -> {data}")
            assert data.get("ok") is True

        # Check index page on LAN IP
        lan_ip = data["ip"]
        with urllib.request.urlopen(f"http://{lan_ip}:8799/", timeout=3) as r:
            body = r.read().decode("utf-8")
            assert r.status == 200 and "2027 · 时光登机牌" in body
            print(f"  GET http://{lan_ip}:8799/ -> 200 OK ({len(body)} bytes)")

        # Check HTTP Range 206 Partial Content
        req = urllib.request.Request(
            "http://127.0.0.1:8799/media/hd.mp4",
            headers={"Range": "bytes=0-1023"},
        )
        with urllib.request.urlopen(req, timeout=3) as r:
            chunk = r.read()
            print(f"  Range GET /media/hd.mp4 -> HTTP {r.status}, Content-Range={r.headers.get('Content-Range')}, len={len(chunk)}")
            assert r.status == 206, f"Expected 206, got {r.status}"
            assert len(chunk) == 1024, f"Expected 1024 bytes, got {len(chunk)}"

        # Check download attachment header
        req2 = urllib.request.Request("http://127.0.0.1:8799/download/mms.mp4", method="GET")
        with urllib.request.urlopen(req2, timeout=3) as r:
            cd = r.headers.get("Content-Disposition", "")
            print(f"  GET /download/mms.mp4 -> Content-Disposition={cd}")
            assert "attachment" in cd.lower()
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait(timeout=5)


def verify_assets() -> None:
    print("== 7. Verify QR Poster & SMS TXT (UTF-8 BOM) ==")
    assert QR_PNG.exists() and QR_PNG.stat().st_size > 20000
    assert SMS_TXT.exists()
    raw = SMS_TXT.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), "SMS TXT missing UTF-8 BOM!"
    txt = raw.decode("utf-8-sig")
    assert "丁未" in txt and "2027" in txt
    print(f"  QR PNG: {QR_PNG.stat().st_size} bytes | SMS TXT: {len(raw)} bytes (UTF-8 BOM OK)")


def main() -> None:
    verify_media()
    verify_assets()
    verify_interactive_card()
    verify_phone_hub()
    print("\nALL AUTOMATED CHECKS PASSED!")


if __name__ == "__main__":
    main()
