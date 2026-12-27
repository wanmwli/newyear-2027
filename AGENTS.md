# newyear-2027 — 《2027 · 时光登机牌》新年创意祝福套件

## 项目目标
围绕 **2026（丙午）→ 2027（丁未羊年 · 喜气洋洋）** 跨年主题，交付一套可直接下载到手机并通过微信/短信发送的原创创意新年祝福套件（高清竖屏小视频、短信彩信极速版、微信动图 GIF、单文件离线手机互动贺卡 HTML、局域网扫码传手机下载中心及文案包）。

## 合规说明
- 2027 年为 **丁未羊年**（喜气洋洋 / 丁未岁启）。
- 视频、动图、QR 海报均使用随附开源字体 `assets/fonts/NotoSansCJKsc-Bold.otf` / `NotoSansCJKsc-Regular.otf`，零商业字库侵权风险。
- 配乐与音效 100% 由 `src/generate_audio.py` 数学合成，画面 100% 由原创 Canvas 程序渲染。

## 目录结构
- `assets/fonts/` — 开源可商用中文字体
- `src/timeline.json` — 画面与音效统一时间轴
- `src/generate_audio.py` — 48kHz 立体声配乐与音效合成器
- `src/video_scene.html` — 确定性 Canvas 动效引擎（支持 `?mode=video` 与 `?mode=gif`）
- `src/render_media.mjs` — Playwright-core + headless Edge + ffmpeg 渲染管线
- `src/serve_for_phone.py` — 局域网手机一键扫码下载中心（监听 `0.0.0.0:8799`，支持 HTTP Range 206）
- `src/launch_phone_hub.py` — 独立脱离进程树启动器
- `src/build_assets.py` — 生成 `dist/创意短信微信文案.txt` (UTF-8 BOM) 与 `dist/扫码下载到手机.png`
- `dist/` — 所有最终交付文件
- `tests/verify_outputs.py` — 全链路自动化校验与截图提取

## 常用命令
```powershell
C:\Python314\python.exe E:\claudecode\newyear-2027\src\generate_audio.py
node E:\claudecode\newyear-2027\src\render_media.mjs
C:\Python314\python.exe E:\claudecode\newyear-2027\src\build_assets.py
C:\Python314\python.exe E:\claudecode\newyear-2027\src\launch_phone_hub.py --server-only
C:\Python314\python.exe E:\claudecode\newyear-2027\tests\verify_outputs.py
```
