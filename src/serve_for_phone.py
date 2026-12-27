"""LAN phone download hub for 2027 New Year Blessing Suite.

Serves mobile-friendly download center on 0.0.0.0:8799 with full HTTP Range
(206 Partial Content) support for smooth iPhone Safari video preview & save.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import socket
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
PORT = int(os.environ.get("NEWYEAR_PORT", "8799"))

FILES = {
    "hd.mp4": ("2027新年祝福-高清竖屏小视频.mp4", "video/mp4"),
    "mms.mp4": ("2027新年祝福-彩信极速版.mp4", "video/mp4"),
    "wechat.gif": ("2027新年祝福-微信动图.gif", "image/gif"),
    "card.html": ("2027新年祝福-手机互动贺卡.html", "text/html; charset=utf-8"),
    "qr.png": ("扫码下载到手机.png", "image/png"),
    "texts.txt": ("创意短信微信文案.txt", "text/plain; charset=utf-8"),
}


def detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("223.5.5.5", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "192.168.1.2"


LAN_IP = detect_lan_ip()


def fmt_size(path: Path) -> str:
    if not path.exists():
        return "未生成"
    sz = path.stat().st_size
    if sz >= 1024 * 1024:
        return f"{sz / (1024 * 1024):.2f} MB"
    return f"{sz / 1024:.0f} KB"


def build_index_html() -> str:
    hd_sz = fmt_size(DIST / FILES["hd.mp4"][0])
    mms_sz = fmt_size(DIST / FILES["mms.mp4"][0])
    gif_sz = fmt_size(DIST / FILES["wechat.gif"][0])
    card_sz = fmt_size(DIST / FILES["card.html"][0])
    texts_raw = (DIST / FILES["texts.txt"][0]).read_text(encoding="utf-8-sig") if (DIST / FILES["texts.txt"][0]).exists() else ""
    escaped_texts = (
        texts_raw.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<title>2027 新年祝福 · 手机一键下载中心</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
    background: linear-gradient(180deg, #070815 0%, #150b27 45%, #2b0d20 100%);
    color: #fff7e6; min-height: 100vh; padding: 20px 14px 44px;
  }}
  .wrap {{ max-width: 680px; margin: 0 auto; }}
  .hero {{
    text-align: center; padding: 24px 18px 20px; border-radius: 24px;
    background: rgba(38, 18, 52, 0.72); border: 1px solid rgba(255, 220, 138, 0.4);
    margin-bottom: 18px;
  }}
  .badge {{
    display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: 12px;
    background: rgba(204, 48, 72, 0.4); border: 1px solid rgba(255, 220, 138, 0.5);
    color: #ffe8a8; margin-bottom: 10px;
  }}
  h1 {{ font-size: 26px; color: #ffd97d; letter-spacing: 1px; }}
  .sub {{ font-size: 13.5px; color: rgba(255, 224, 175, 0.8); margin-top: 8px; line-height: 1.6; }}
  .grid {{ display: grid; gap: 14px; margin-bottom: 18px; }}
  .card {{
    background: rgba(28, 14, 40, 0.82); border: 1px solid rgba(255, 218, 128, 0.3);
    border-radius: 20px; padding: 16px;
  }}
  .card h2 {{ font-size: 17px; color: #ffe4a3; margin-bottom: 4px; }}
  .meta {{ font-size: 12px; color: rgba(255, 218, 165, 0.7); margin-bottom: 10px; }}
  video, .gif-preview {{
    width: 100%; max-height: 360px; object-fit: contain;
    border-radius: 14px; background: #090612; margin-bottom: 10px;
  }}
  .btns {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  a.btn, button.btn {{
    flex: 1; min-width: 130px; text-align: center; text-decoration: none; cursor: pointer;
    padding: 11px 14px; border-radius: 12px; font-size: 14px; font-weight: 700;
    border: 1px solid rgba(255, 220, 138, 0.45);
    background: rgba(255, 218, 128, 0.14); color: #fff4d4; font-family: inherit;
  }}
  a.btn.primary, button.btn.primary {{
    background: linear-gradient(135deg, #fff1be 0%, #ffd26a 55%, #f59e0b 100%);
    color: #2c1306; border: none;
  }}
  .qr-box {{
    display: flex; align-items: center; gap: 14px; flex-wrap: wrap; justify-content: center;
  }}
  .qr-box img {{ width: 170px; border-radius: 14px; background: #fff; padding: 6px; }}
  .tip-list {{ font-size: 13px; color: rgba(255, 232, 195, 0.85); line-height: 1.75; }}
  .texts-box {{
    white-space: pre-wrap; font-size: 13px; line-height: 1.65;
    background: rgba(10, 6, 18, 0.65); border-radius: 12px; padding: 12px;
    border: 1px solid rgba(255, 218, 128, 0.22); max-height: 260px; overflow-y: auto;
    color: #ffeec8; margin-bottom: 10px;
  }}
  .toast {{
    position: fixed; top: 18px; left: 50%; transform: translateX(-50%);
    background: #ffd97d; color: #2c1306; padding: 8px 18px; border-radius: 999px;
    font-weight: 700; font-size: 13px; display: none; z-index: 99;
  }}
</style>
</head>
<body>
<div class="toast" id="toast">已复制到剪贴板</div>
<div class="wrap">
  <section class="hero">
    <div class="badge">✦ 丁未羊年 · 喜气洋洋 ✦</div>
    <h1>2027 · 时光登机牌</h1>
    <p class="sub">手机与电脑连接同一 Wi-Fi，打开 <strong>http://{LAN_IP}:{PORT}/</strong><br/>即可一键保存到手机相册，直接通过微信或短信发送！</p>
  </section>

  <div class="grid">
    <section class="card">
      <h2>🎬 高清竖屏小视频（微信 / 朋友圈 / iMessage 首选）</h2>
      <div class="meta">1080×1920 · 30fps · 20秒原创立体声配乐 · 体积 {hd_sz}</div>
      <video controls playsinline preload="metadata" src="/media/hd.mp4"></video>
      <div class="btns">
        <a class="btn primary" href="/download/hd.mp4">⬇ 下载高清视频到手机</a>
        <a class="btn" href="/media/hd.mp4" target="_blank">在线全屏播放</a>
      </div>
    </section>

    <section class="card">
      <h2>📲 短信彩信极速版小视频（弱网 / 彩信专用）</h2>
      <div class="meta">720×1280 · 24fps · 20秒轻量压缩 · 体积 {mms_sz}</div>
      <div class="btns">
        <a class="btn primary" href="/download/mms.mp4">⬇ 下载彩信极速版</a>
        <a class="btn" href="/media/mms.mp4" target="_blank">预览</a>
      </div>
    </section>

    <section class="card">
      <h2>✨ 微信自动播放创意动图（GIF 表情 / 聊天直发）</h2>
      <div class="meta">6.5 秒精华循环 · 翻页时钟+登机牌+烟花 · 体积 {gif_sz}</div>
      <img class="gif-preview" src="/media/wechat.gif" alt="2027 微信动图预览" />
      <div class="btns">
        <a class="btn primary" href="/download/wechat.gif">⬇ 下载动图（也可长按保存）</a>
      </div>
    </section>

    <section class="card">
      <h2>🎫 手机互动祝福贺卡（可撕票 + 烟花 + 抽上上签 + 生成海报）</h2>
      <div class="meta">单文件零依赖 · 离线可用 · 体积 {card_sz}</div>
      <div class="btns">
        <a class="btn primary" href="/play/card">🚀 立即打开互动体验</a>
        <a class="btn" href="/download/card.html">⬇ 下载 HTML 文件</a>
      </div>
    </section>

    <section class="card">
      <h2>💬 创意「时光登机牌」短信 / 微信文案包</h2>
      <div class="meta">4 套原创文案（通用 / 长辈 / 朋友 / 同事客户）</div>
      <div class="texts-box" id="textsRaw">{escaped_texts}</div>
      <div class="btns">
        <button class="btn primary" onclick="copyAll()">📋 一键复制全部文案</button>
        <a class="btn" href="/download/texts.txt">⬇ 下载 TXT 文案</a>
      </div>
    </section>

    <section class="card">
      <h2>📷 扫码直达本页 &amp; iPhone / 安卓保存指南</h2>
      <div class="qr-box">
        <img src="/media/qr.png" alt="扫码下载二维码" />
        <div class="tip-list">
          <strong>• iPhone / Safari：</strong>点击「下载」后点地址栏蓝色箭头 → 下载内容 → 打开视频 → 左下角分享 → <strong>存储视频</strong>（即入相册）。<br/>
          <strong>• 微信内置浏览器：</strong>如提示受限，点右上角「⋯」→ <strong>在浏览器打开</strong>。<br/>
          <strong>• 安卓手机：</strong>点击下载后自动保存至 Download 目录或相册。<br/>
          <strong>• 动图 GIF：</strong>手机端也可直接长按上方动图「保存到相册」。
        </div>
      </div>
    </section>
  </div>
</div>
<script>
function toast(m){{
  const t = document.getElementById('toast');
  t.textContent = m; t.style.display = 'block';
  setTimeout(()=> t.style.display = 'none', 1800);
}}
function copyAll(){{
  const txt = document.getElementById('textsRaw').innerText;
  if(navigator.clipboard && navigator.clipboard.writeText){{
    navigator.clipboard.writeText(txt).then(()=>toast('已复制全部文案')).catch(()=>fallback(txt));
  }} else fallback(txt);
}}
function fallback(txt){{
  const ta = document.createElement('textarea'); ta.value = txt;
  document.body.appendChild(ta); ta.select();
  try {{ document.execCommand('copy'); toast('已复制全部文案'); }} catch {{ toast('请长按文本框手动复制'); }}
  ta.remove();
}}
</script>
</body>
</html>"""


class PhoneHubHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        pass

    def _send_bytes(self, body: bytes, ctype: str, status: int = 200, extra_headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, file_path: Path, ctype: str, as_attachment: bool = False) -> None:
        if not file_path.exists():
            self._send_bytes(b"File not found", "text/plain", 404)
            return

        total = file_path.stat().st_size
        range_hdr = self.headers.get("Range")
        start = 0
        end = total - 1
        status = 200

        if range_hdr and not as_attachment:
            m = re.match(r"bytes=(\d*)-(\d*)", range_hdr.strip())
            if m:
                g1, g2 = m.group(1), m.group(2)
                if g1:
                    start = int(g1)
                if g2:
                    end = min(int(g2), total - 1)
                if not g1 and g2:
                    start = max(0, total - int(g2))
                    end = total - 1
                if start >= total or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{total}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = 206

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        if as_attachment:
            encoded = urllib.parse.quote(file_path.name)
            ascii_fallback = "newyear2027" + file_path.suffix
            self.send_header(
                "Content-Disposition",
                f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded}",
            )
        self.end_headers()

        chunk_size = 64 * 1024
        with file_path.open("rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(chunk_size, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break
                remaining -= len(chunk)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if path == "/api/health":
            payload = json.dumps({"ok": True, "ip": LAN_IP, "port": PORT}, ensure_ascii=False).encode("utf-8")
            self._send_bytes(payload, "application/json; charset=utf-8")
            return

        if path in ("/", "/index.html"):
            html = build_index_html().encode("utf-8")
            self._send_bytes(html, "text/html; charset=utf-8")
            return

        if path == "/play/card":
            fname, ctype = FILES["card.html"]
            self._serve_file(DIST / fname, ctype, as_attachment=False)
            return

        if path.startswith("/media/"):
            key = path[len("/media/"):]
            if key in FILES:
                fname, ctype = FILES[key]
                self._serve_file(DIST / fname, ctype, as_attachment=False)
                return
            self._send_bytes(b"Not found", "text/plain", 404)
            return

        if path.startswith("/download/"):
            key = path[len("/download/"):]
            if key in FILES:
                fname, ctype = FILES[key]
                self._serve_file(DIST / fname, ctype, as_attachment=True)
                return
            self._send_bytes(b"Not found", "text/plain", 404)
            return

        self._send_bytes(b"Not found", "text/plain", 404)


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), PhoneHubHandler)
    print(f"2027 New Year Phone Hub listening on http://0.0.0.0:{PORT}/ (LAN: http://{LAN_IP}:{PORT}/)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
