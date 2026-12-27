// Deterministic Playwright-core + headless Edge -> ffmpeg media renderer
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { spawn, execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("E:/claudecode/douyin-bot/node_modules/playwright-core");

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const DIST = path.join(ROOT, "dist");
const BUILD = path.join(ROOT, "build");
const GIF_FRAMES_DIR = path.join(BUILD, "gif_frames");
const AUDIO_WAV = path.join(BUILD, "audio_20s.wav");

const EDGE_EXE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const OUT_HD_MP4 = path.join(DIST, "2027新年祝福-高清竖屏小视频.mp4");
const OUT_MMS_MP4 = path.join(DIST, "2027新年祝福-彩信极速版.mp4");
const OUT_GIF = path.join(DIST, "2027新年祝福-微信动图.gif");

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".otf": "font/otf",
  ".ttf": "font/ttf",
  ".png": "image/png",
  ".css": "text/css; charset=utf-8"
};

function startStaticServer() {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
      const safeRel = path.normalize(urlPath).replace(/^(\.\.[\/\\])+/, "");
      const filePath = path.join(ROOT, safeRel === "/" ? "src/video_scene.html" : safeRel);
      if (!filePath.startsWith(ROOT) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(filePath).pipe(res);
    });
    srv.listen(0, "127.0.0.1", () => {
      const addr = srv.address();
      resolve({ server: srv, baseUrl: `http://127.0.0.1:${addr.port}` });
    });
  });
}

function writeWithBackpressure(stream, chunk) {
  return new Promise((resolve, reject) => {
    const ok = stream.write(chunk);
    if (ok) {
      resolve();
    } else {
      stream.once("drain", resolve);
      stream.once("error", reject);
    }
  });
}

async function renderHdVideo(browser, baseUrl) {
  console.log("=== Pipeline A: 1080x1920 30fps 20s HD MP4 ===");
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on("pageerror", (err) => console.error("[pageerror]", err));
  await page.goto(`${baseUrl}/src/video_scene.html?mode=video`, { waitUntil: "networkidle" });
  const info = await page.evaluate(() => window.initScene());
  console.log("Scene initialized:", info);
  if (!info.fontLoadedBold || !info.fontLoadedRegular) {
    throw new Error(`Font NotoSans2027 failed to load: ${JSON.stringify(info)}`);
  }

  const ffArgs = [
    "-y",
    "-f", "image2pipe",
    "-vcodec", "mjpeg",
    "-framerate", "30",
    "-i", "-",
    "-i", AUDIO_WAV,
    "-c:v", "libx264",
    "-profile:v", "high",
    "-level", "4.1",
    "-vf", "scale=in_range=full:out_range=limited,format=yuv420p",
    "-color_range", "tv",
    "-pix_fmt", "yuv420p",
    "-crf", "20",
    "-preset", "medium",
    "-c:a", "aac",
    "-b:a", "192k",
    "-ar", "48000",
    "-movflags", "+faststart",
    "-shortest",
    OUT_HD_MP4
  ];

  const ff = spawn("ffmpeg", ffArgs, { stdio: ["pipe", "inherit", "pipe"] });
  let stderrBuf = "";
  ff.stderr.on("data", (d) => { stderrBuf += d.toString(); });
  const ffDone = new Promise((resolve, reject) => {
    ff.on("error", reject);
    ff.on("close", (code) => {
      if (code === 0) resolve();
      else reject(new Error(`ffmpeg exited with ${code}:\n${stderrBuf.slice(-2000)}`));
    });
  });

  const t0 = Date.now();
  const total = info.totalFrames;
  for (let i = 0; i < total; i++) {
    await page.evaluate((idx) => window.renderFrame(idx), i);
    const buf = await page.screenshot({ type: "jpeg", quality: 98 });
    await writeWithBackpressure(ff.stdin, buf);
    if ((i + 1) % 60 === 0 || i === total - 1) {
      const elapsed = ((Date.now() - t0) / 1000).toFixed(1);
      const fpsActual = ((i + 1) / ((Date.now() - t0) / 1000)).toFixed(1);
      console.log(`  HD frame ${i + 1}/${total} (${elapsed}s, ${fpsActual} fps)`);
    }
  }
  ff.stdin.end();
  await ffDone;
  await ctx.close();

  const mb = (fs.statSync(OUT_HD_MP4).size / (1024 * 1024)).toFixed(2);
  console.log(`HD MP4 ready: ${OUT_HD_MP4} (${mb} MB)`);
}

function renderMmsVideo() {
  console.log("=== Pipeline B: 720x1280 24fps MMS MP4 (< 2.0 MB) ===");
  for (const crf of [26, 28, 30, 32]) {
    execFileSync("ffmpeg", [
      "-y",
      "-i", OUT_HD_MP4,
      "-vf", "scale=720:1280:flags=lanczos,fps=24",
      "-c:v", "libx264",
      "-profile:v", "main",
      "-pix_fmt", "yuv420p",
      "-crf", String(crf),
      "-preset", "medium",
      "-c:a", "aac",
      "-b:a", "96k",
      "-ar", "48000",
      "-movflags", "+faststart",
      OUT_MMS_MP4
    ], { stdio: "pipe" });
    const bytes = fs.statSync(OUT_MMS_MP4).size;
    const mb = bytes / (1024 * 1024);
    console.log(`  MMS attempt crf=${crf}: ${mb.toFixed(2)} MB`);
    if (mb < 2.0) return;
  }
  throw new Error("Could not compress MMS MP4 under 2.0 MB");
}

async function renderGif(browser, baseUrl) {
  console.log("=== Pipeline C: 480x854 15fps 6.5s WeChat GIF (< 4.5 MB) ===");
  fs.rmSync(GIF_FRAMES_DIR, { recursive: true, force: true });
  fs.mkdirSync(GIF_FRAMES_DIR, { recursive: true });

  const ctx = await browser.newContext({ viewport: { width: 480, height: 854 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  await page.goto(`${baseUrl}/src/video_scene.html?mode=gif`, { waitUntil: "networkidle" });
  const info = await page.evaluate(() => window.initScene());
  console.log("GIF scene initialized:", info);

  const t0 = Date.now();
  for (let i = 0; i < info.totalFrames; i++) {
    await page.evaluate((idx) => window.renderFrame(idx), i);
    const outPath = path.join(GIF_FRAMES_DIR, `f_${String(i).padStart(4, "0")}.png`);
    await page.screenshot({ path: outPath, type: "png" });
  }
  console.log(`  Captured ${info.totalFrames} PNG frames in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  await ctx.close();

  const palettePath = path.join(BUILD, "gif_palette.png");
  const attempts = [
    { scale: "480:854", colors: 192, fps: 15, bayer: 3 },
    { scale: "480:854", colors: 128, fps: 15, bayer: 3 },
    { scale: "420:746", colors: 128, fps: 12, bayer: 2 },
    { scale: "360:640", colors: 96, fps: 12, bayer: 2 }
  ];

  for (const cfg of attempts) {
    execFileSync("ffmpeg", [
      "-y",
      "-framerate", "15",
      "-i", path.join(GIF_FRAMES_DIR, "f_%04d.png"),
      "-vf", `fps=${cfg.fps},scale=${cfg.scale}:flags=lanczos,palettegen=max_colors=${cfg.colors}:stats_mode=diff`,
      palettePath
    ], { stdio: "pipe" });

    execFileSync("ffmpeg", [
      "-y",
      "-framerate", "15",
      "-i", path.join(GIF_FRAMES_DIR, "f_%04d.png"),
      "-i", palettePath,
      "-lavfi", `fps=${cfg.fps},scale=${cfg.scale}:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=${cfg.bayer}:diff_mode=rectangle`,
      "-loop", "0",
      OUT_GIF
    ], { stdio: "pipe" });

    const mb = fs.statSync(OUT_GIF).size / (1024 * 1024);
    console.log(`  GIF attempt ${cfg.scale} ${cfg.colors}col ${cfg.fps}fps: ${mb.toFixed(2)} MB`);
    if (mb < 4.45) return;
  }
  throw new Error("Could not compress GIF under 4.5 MB");
}

async function main() {
  fs.mkdirSync(DIST, { recursive: true });
  if (!fs.existsSync(AUDIO_WAV)) {
    throw new Error(`Missing audio track: ${AUDIO_WAV}`);
  }
  const { server, baseUrl } = await startStaticServer();
  const browser = await chromium.launch({
    executablePath: EDGE_EXE,
    headless: true,
    args: ["--no-sandbox", "--disable-gpu-sandbox", "--disable-dev-shm-usage"]
  });
  try {
    await renderHdVideo(browser, baseUrl);
    renderMmsVideo();
    await renderGif(browser, baseUrl);
  } finally {
    await browser.close();
    server.close();
  }
  console.log("=== All media renders finished! ===");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
