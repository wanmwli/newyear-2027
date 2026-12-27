"""Generate creative SMS/WeChat copy pack (UTF-8 BOM) and QR download poster."""

from __future__ import annotations

import socket
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
FONTS = ROOT / "assets" / "fonts"

FONT_BOLD = FONTS / "NotoSansCJKsc-Bold.otf"
FONT_REG = FONTS / "NotoSansCJKsc-Regular.otf"

PORT = 8799


def detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("223.5.5.5", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "192.168.1.2"


def write_sms_copy() -> Path:
    text = """========================================
  2027 丁未吉年 ·「时光登机牌」创意祝福文案
  （适配短信 / 微信好友 / 微信群 / 朋友圈）
========================================

【01 · 通用百搭版（朋友圈 / 微信群）】
🎫 叮！你有一张 2027 头等舱登机牌待查收！
━━━━━━━━━━━━━━
✈ 航线：2026（丙午岁末） →  2027（丁未吉年 · 喜气洋洋）
👤 旅客：屏幕前最好的你
💺 座位：幸运头等座 01A
🚪 登机口：梦想直达
🧳 行李限额：烦恼清零 · 好运满仓 · 平安顺遂
━━━━━━━━━━━━━━
旧岁千般皆过往，新年万事尽可期。
愿你在 2027 喜气洋洋，山海皆可平，所求皆如愿！


【02 · 家人长辈版（温馨朴实）】
爸妈/家人，2027 丁未羊年到啦！
特意给咱们全家发一张「2027 平安健康登机牌」：
▪ 航线：告别 2026 的忙碌，直飞 2027 的安康
▪ 座位：团圆幸福座
▪ 行李：身体健康、吃好睡香、笑口常开
新的一年不求大富大贵，只愿全家平平安安、喜气洋洋，岁岁常相伴！


【03 · 挚友闺蜜版（轻松有梗）】
宝子/老铁，你的 2027 新年专列马上起飞！
🎫 航班号：NYE-2027-0101
⚠ 登机提醒：请自觉丢弃 2026 的水逆、熬夜和焦虑，仅允许携带开心、发财、好睡眠与暴瘦指标。
📌 票据说明：全年有效，不可退票，只能越过越快乐！
2027 丁未吉年，继续一起闪闪发光、喜气洋洋！


【04 · 同事客户版（得体大气）】
尊敬的伙伴/老师，您好！
值此 2026 岁末、2027 丁未启新之际，谨为您送上专属「2027 合作共赢登机牌」：
感恩过去一年的信任与同行，愿新的一年事业腾飞、项目顺遂、万事胜意、阖家安康！
预祝 2027 新年快乐，喜气洋洋，携手再创佳绩！
"""
    out = DIST / "创意短信微信文案.txt"
    DIST.mkdir(parents=True, exist_ok=True)
    # UTF-8 with BOM for clean Windows Notepad viewing
    out.write_bytes(text.encode("utf-8-sig"))
    print(f"SMS copy written: {out}")
    return out


def generate_qr_poster(url: str) -> Path:
    BUILD.mkdir(parents=True, exist_ok=True)
    url_file = BUILD / "hub_url.txt"
    url_file.write_text(url, encoding="ascii")
    raw_qr = BUILD / "hub_qr_raw.png"

    # Use textfile= to avoid ffmpeg filtergraph colon escaping issues with http:// and :8799
    tf_escaped = str(url_file).replace("\\", "/").replace(":", "\\:")
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"qrencodesrc=textfile='{tf_escaped}':level=H:qrcode_width=520:padded_qrcode_width=560:fc=0x1d1130:bc=0xffffff",
        "-frames:v", "1",
        str(raw_qr),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg qrencodesrc failed:\n{res.stderr}")

    # Compose styled poster (900x1280) with open-source NotoSansCJKsc fonts
    W, H = 900, 1280
    img = Image.new("RGB", (W, H), (14, 9, 26))
    draw = ImageDraw.Draw(img)

    # Vertical festive night-crimson gradient
    for y in range(H):
        t = y / H
        if t < 0.5:
            u = t / 0.5
            r = int(7 + (24 - 7) * u)
            g = int(8 + (11 - 8) * u)
            b = int(22 + (39 - 22) * u)
        else:
            u = (t - 0.5) / 0.5
            r = int(24 + (48 - 24) * u)
            g = int(11 + (16 - 11) * u)
            b = int(39 + (32 - 39) * u)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # Outer double gilded border
    draw.rounded_rectangle([38, 38, W - 38, H - 38], radius=36, outline=(255, 217, 125), width=4)
    draw.rounded_rectangle([54, 54, W - 54, H - 54], radius=28, outline=(180, 130, 62), width=2)

    f_badge = ImageFont.truetype(str(FONT_BOLD), 26)
    f_title = ImageFont.truetype(str(FONT_BOLD), 66)
    f_sub = ImageFont.truetype(str(FONT_REG), 28)
    f_url = ImageFont.truetype(str(FONT_BOLD), 30)
    f_tip = ImageFont.truetype(str(FONT_REG), 21)
    f_tip_b = ImageFont.truetype(str(FONT_BOLD), 24)

    # Top pill
    draw.rounded_rectangle([240, 92, 660, 148], radius=28, fill=(140, 28, 52), outline=(255, 217, 125), width=2)
    draw.text((W // 2, 120), "丁未羊年 · 喜气洋洋", font=f_badge, fill=(255, 232, 168), anchor="mm")

    draw.text((W // 2, 215), "2027 · 时光登机牌", font=f_title, fill=(255, 224, 138), anchor="mm")
    draw.text((W // 2, 286), "手机扫码 · 一键下载视频 / 动图 / 互动贺卡", font=f_sub, fill=(255, 244, 220), anchor="mm")

    # White QR frame card
    qr_box_y = 342
    qr_size = 516
    qr_x = (W - qr_size) // 2
    draw.rounded_rectangle([qr_x - 28, qr_box_y - 24, qr_x + qr_size + 28, qr_box_y + qr_size + 24], radius=28, fill=(255, 255, 255))
    qr_img = Image.open(raw_qr).convert("RGB").resize((qr_size, qr_size), Image.NEAREST)
    img.paste(qr_img, (qr_x, qr_box_y))

    draw.text((W // 2, 928), url, font=f_url, fill=(255, 217, 125), anchor="mm")

    # Instructions panel (generous margins so no text ever touches border)
    draw.rounded_rectangle([80, 972, W - 80, 1160], radius=22, fill=(38, 19, 48), outline=(218, 165, 78), width=2)
    draw.text((W // 2, 1012), "使用步骤（需先启动「扫码传手机」快捷方式）", font=f_tip_b, fill=(255, 230, 158), anchor="mm")
    draw.text((W // 2, 1058), "1. 手机与电脑连同一 Wi-Fi，用相机或微信扫上方二维码", font=f_tip, fill=(255, 242, 218), anchor="mm")
    draw.text((W // 2, 1094), "2. 一键保存高清视频 / 彩信版 / 动图，直接发微信或短信", font=f_tip, fill=(255, 242, 218), anchor="mm")
    draw.text((W // 2, 1130), "备用：也可通过「微信文件传输助手」直发 dist 目录文件", font=f_tip, fill=(255, 216, 158), anchor="mm")

    draw.text((W // 2, 1194), "开源字体 Noto Sans CJK SC · 原创音画零版权风险", font=ImageFont.truetype(str(FONT_REG), 19), fill=(195, 170, 145), anchor="mm")

    out = DIST / "扫码下载到手机.png"
    img.save(out, format="PNG")
    print(f"QR poster written: {out} -> {url}")
    return out


def main() -> None:
    ip = detect_lan_ip()
    url = f"http://{ip}:{PORT}/"
    write_sms_copy()
    generate_qr_poster(url)


if __name__ == "__main__":
    main()
