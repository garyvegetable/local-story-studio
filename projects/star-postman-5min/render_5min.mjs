import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { createCanvas, GlobalFonts, loadImage } from '@napi-rs/canvas';

const projectDir = path.dirname(fileURLToPath(import.meta.url));
const platesDir = path.join(projectDir, 'plates');
const timings = JSON.parse(fs.readFileSync(path.join(projectDir, 'timings.json'), 'utf8'));
const scriptSpec = JSON.parse(fs.readFileSync(path.join(projectDir, 'script.json'), 'utf8'));

GlobalFonts.registerFromPath(
  '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/4a418d1fa4860652a3241e8ee457806c8557fc64.asset/AssetData/Yuanti.ttc',
  'YuantiSC'
);

const W = 1920, H = 1080, FPS = 24;
const duration = timings.duration;
const totalFrames = Math.ceil(duration * FPS);
const shots = timings.shots;
const words = timings.words;
const captions = timings.captions;
const noCaptionTexts = new Set(
  (scriptSpec.lines || []).filter(l => l.noCaption).map(l => String(l.text || '').trim())
);

// Scene config: plate file, slow Ken Burns vector, glowing anchor points (normalized x,y), particle mode
const SCENE_META = {
  1: { file: 'plate_01_moon_boat.jpg',       z0: 1.00, z1: 1.07, px0: -18, px1: 18,  py0: 0,  py1: -10, glow: [[0.43, 0.55, 130], [0.63, 0.51, 160]], mode: 'stars' },
  2: { file: 'plate_02_cloud_sea.jpg',       z0: 1.06, z1: 1.00, px0: 16,  px1: -16, py0: -6, py1: 8,   glow: [[0.465, 0.295, 175]], mode: 'stars' },
  3: { file: 'plate_03_bunny_cottage.jpg',   z0: 1.00, z1: 1.06, px0: -14, px1: 16,  py0: 4,  py1: -8,  glow: [[0.675, 0.695, 155], [0.69, 0.34, 95], [0.835, 0.56, 95]], mode: 'dust' },
  4: { file: 'plate_04_lotus_pond.jpg',      z0: 1.07, z1: 1.01, px0: 14,  px1: -18, py0: -4, py1: 6,   glow: [[0.60, 0.56, 160]], mode: 'fireflies' },
  5: { file: 'plate_05_hedgehog_hollow.jpg', z0: 1.00, z1: 1.06, px0: -12, px1: 12,  py0: 6,  py1: -6,  glow: [[0.61, 0.65, 165]], mode: 'fireflies' },
  6: { file: 'plate_06_moonlight_window.jpg',z0: 1.06, z1: 1.00, px0: -18, px1: 14,  py0: -8, py1: 4,   glow: [[0.655, 0.355, 160], [0.865, 0.30, 175]], mode: 'dust' },
  7: { file: 'plate_07_bedroom_huahua.jpg',  z0: 1.00, z1: 1.06, px0: 10,  px1: -12, py0: 0,  py1: -8,  glow: [[0.77, 0.56, 130], [0.90, 0.51, 140]], mode: 'dust', breathCue: true },
  8: { file: 'plate_08_final_goodnight.jpg', z0: 1.02, z1: 1.08, px0: 0,   px1: 0,   py0: -4, py1: 8,   glow: [[0.672, 0.695, 170]], mode: 'stars', breathCue: true },
};

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, u) => a + (b - a) * u;
const smootherstep = u => {
  u = clamp(u);
  return u * u * u * (u * (u * 6 - 15) + 10);
};

// Deterministic ambient particles (twinkling star dust & soft fireflies)
let rng = 20261226;
const rand = () => { rng = (rng * 16807) % 2147483647; return (rng - 1) / 2147483646; };
const MOTES = Array.from({ length: 42 }, () => ({
  x: rand(), y: rand() * 0.88,
  r: 1.8 + rand() * 3.8,
  spd: 0.25 + rand() * 0.55,
  driftX: (rand() - 0.5) * 0.015,
  driftY: -0.008 - rand() * 0.012,
  ph: rand() * Math.PI * 2,
  warm: rand() > 0.28,
}));

// Subtle warm storybook paper vignette pre-baked once
const vigCanvas = createCanvas(W, H);
const vctx = vigCanvas.getContext('2d');
const vg = vctx.createRadialGradient(W / 2, H * 0.44, H * 0.32, W / 2, H * 0.5, W * 0.68);
vg.addColorStop(0, 'rgba(0,0,0,0)');
vg.addColorStop(0.75, 'rgba(14, 12, 28, 0.22)');
vg.addColorStop(1, 'rgba(8, 8, 22, 0.52)');
vctx.fillStyle = vg;
vctx.fillRect(0, 0, W, H);

function drawCoverImage(ctx, img, zoom, panX, panY) {
  const iw = img.width, ih = img.height;
  const baseScale = Math.max(W / iw, H / ih) * zoom;
  const dw = iw * baseScale, dh = ih * baseScale;
  const dx = (W - dw) / 2 + panX;
  const dy = (H - dh) / 2 + panY;
  ctx.drawImage(img, dx, dy, dw, dh);
}

function drawParticles(ctx, t, mode, alpha = 1) {
  if (alpha <= 0.01) return;
  ctx.save();
  ctx.globalCompositeOperation = 'screen';
  const count = mode === 'fireflies' ? 38 : mode === 'dust' ? 28 : 30;
  for (let i = 0; i < count; i++) {
    const m = MOTES[i];
    const px = ((m.x + t * m.driftX + Math.sin(t * m.spd + m.ph) * 0.014) % 1 + 1) % 1;
    const py = ((m.y + t * m.driftY) % 0.90 + 0.90) % 0.90;
    const tw = 0.25 + 0.75 * (0.5 + 0.5 * Math.sin(t * (1.2 + m.spd) + m.ph));
    const x = px * W, y = py * H;
    const rr = mode === 'fireflies' ? m.r * 2.8 : m.r * 1.9;
    const g = ctx.createRadialGradient(x, y, 0.5, x, y, rr * 2.6);
    if (m.warm || mode === 'fireflies') {
      g.addColorStop(0, `rgba(255, 240, 185, ${0.58 * tw * alpha})`);
      g.addColorStop(0.45, `rgba(255, 212, 128, ${0.22 * tw * alpha})`);
      g.addColorStop(1, 'rgba(255, 200, 110, 0)');
    } else {
      g.addColorStop(0, `rgba(224, 236, 255, ${0.42 * tw * alpha})`);
      g.addColorStop(1, 'rgba(180, 205, 255, 0)');
    }
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x, y, rr * 2.6, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function drawGlowAnchors(ctx, t, anchors, strength = 1) {
  if (!anchors || !anchors.length) return;
  ctx.save();
  ctx.globalCompositeOperation = 'screen';
  for (let i = 0; i < anchors.length; i++) {
    const [nx, ny, baseR] = anchors[i];
    const pulse = 0.85 + 0.15 * Math.sin(t * 1.4 + i * 2.1);
    const r = baseR * pulse;
    const gx = nx * W, gy = ny * H;
    const g = ctx.createRadialGradient(gx, gy, r * 0.08, gx, gy, r);
    g.addColorStop(0, `rgba(255, 234, 168, ${0.20 * strength * pulse})`);
    g.addColorStop(0.5, `rgba(255, 206, 118, ${0.08 * strength * pulse})`);
    g.addColorStop(1, 'rgba(255, 195, 100, 0)');
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(gx, gy, r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function drawSoftBreathCue(ctx, t, sid) {
  // Whisper-subtle breathing halo in upper sky on final two calm scenes
  const br = 0.5 + 0.5 * Math.sin(t * 0.92); // ~6.8s slow soothing breath cycle!
  const cx = sid === 8 ? W * 0.20 : W * 0.50;
  const cy = sid === 8 ? 225 : 155;
  ctx.save();
  const fadeAlpha = sid === 8 ? 0.48 : 0.42;
  ctx.globalAlpha = fadeAlpha;
  ctx.strokeStyle = 'rgba(255, 238, 192, 0.72)';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.arc(cx, cy, 38 + br * 16, 0, Math.PI * 2);
  ctx.stroke();

  ctx.fillStyle = 'rgba(255, 244, 212, 0.88)';
  ctx.font = '24px YuantiSC';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(br > 0.5 ? '慢慢吸气' : '轻轻呼气', cx, cy + 78);
  ctx.restore();
}

function drawBedtimeCaption(ctx, t) {
  const cap = captions.find(c => t >= c.start && t <= c.end);
  if (!cap) return;
  const text = cap.text.trim();
  if (noCaptionTexts.has(text)) return;

  // Smooth fade-in/fade-out per subtitle line
  const fin = smootherstep((t - cap.start) / 0.45);
  const fout = smootherstep((cap.end - t) / 0.55);
  const vis = Math.min(fin, fout);
  if (vis <= 0.01) return;

  // Dim gently across the last 90 seconds so text never glares
  const dimFactor = t > duration - 90 ? lerp(1.0, 0.68, smootherstep((t - (duration - 90)) / 70)) : 1.0;

  ctx.save();
  ctx.globalAlpha = vis * dimFactor;
  // Soft feathered bottom scrim (no harsh dark pill border!)
  const scrim = ctx.createLinearGradient(0, H - 205, 0, H);
  scrim.addColorStop(0, 'rgba(10, 10, 24, 0)');
  scrim.addColorStop(0.55, 'rgba(10, 10, 24, 0.48)');
  scrim.addColorStop(1, 'rgba(8, 8, 20, 0.72)');
  ctx.fillStyle = scrim;
  ctx.fillRect(0, H - 205, W, 205);

  ctx.font = '38px YuantiSC';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const totalW = ctx.measureText(text).width;
  const cy = H - 78;

  // Gentle soft shadow for legibility on cold-press watercolor grain
  ctx.fillStyle = 'rgba(10, 8, 22, 0.72)';
  ctx.fillText(text, W / 2, cy + 3);

  // Soft muted ivory base
  ctx.fillStyle = 'rgba(248, 238, 214, 0.58)';
  ctx.fillText(text, W / 2, cy);

  // Progressive gentle warm-cream highlight (never harsh electric yellow!)
  const lineWords = words.filter(w => w.start >= cap.start - 0.14 && w.end <= cap.end + 0.18);
  const normCap = text.replace(/[，。！？、：；“”‘’—\s]/g, '');
  let elapsed = 0;
  for (const w of lineWords) {
    if (t >= w.end) elapsed += w.clean.length;
    else if (t >= w.start) elapsed += w.clean.length * clamp((t - w.start) / Math.max(0.05, w.end - w.start));
  }
  const ratio = lineWords.length
    ? clamp(elapsed / Math.max(1, normCap.length))
    : clamp((t - cap.start) / Math.max(0.1, cap.end - cap.start));

  const startX = W / 2 - totalW / 2;
  ctx.save();
  ctx.beginPath();
  ctx.rect(startX - 8, cy - 34, totalW * ratio + 16, 68);
  ctx.clip();
  ctx.fillStyle = '#FFF2CF';
  ctx.fillText(text, W / 2, cy);
  ctx.restore();
  ctx.restore();
}

function drawOpeningTitle(ctx, t) {
  if (t > 8.5) return;
  const aIn = smootherstep((t - 0.4) / 1.4);
  const aOut = smootherstep((8.5 - t) / 1.8);
  const alpha = Math.min(aIn, aOut);
  if (alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = 'bold 76px YuantiSC';
  ctx.lineWidth = 10;
  ctx.strokeStyle = 'rgba(20, 16, 38, 0.72)';
  ctx.strokeText('晚安，桃子妹妹和花花', W / 2, 138);
  ctx.fillStyle = '#FFF2CF';
  ctx.fillText('晚安，桃子妹妹和花花', W / 2, 138);

  ctx.font = '32px YuantiSC';
  ctx.fillStyle = 'rgba(235, 224, 255, 0.86)';
  ctx.fillText('阿橘的五分钟晚安绘本', W / 2, 206);
  ctx.restore();
}

async function renderCover(img1) {
  const c = createCanvas(W, H);
  const ctx = c.getContext('2d');
  drawCoverImage(ctx, img1, 1.02, 0, 0);

  // Subtle warm-indigo top-left gradient for crisp cover typography
  const grad = ctx.createRadialGradient(W * 0.28, H * 0.24, 80, W * 0.35, H * 0.32, 920);
  grad.addColorStop(0, 'rgba(18, 16, 40, 0.58)');
  grad.addColorStop(1, 'rgba(18, 16, 40, 0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  ctx.textAlign = 'left';
  ctx.lineWidth = 11;
  ctx.strokeStyle = 'rgba(22, 16, 36, 0.82)';
  ctx.font = 'bold 78px YuantiSC';
  ctx.strokeText('晚安，', 88, 108);
  ctx.fillStyle = '#FFF7E4';
  ctx.fillText('晚安，', 88, 108);

  ctx.font = 'bold 88px YuantiSC';
  ctx.strokeText('桃子妹妹和花花', 88, 206);
  ctx.fillStyle = '#FFE49A';
  ctx.fillText('桃子妹妹和花花', 88, 206);

  ctx.fillStyle = 'rgba(224, 134, 118, 0.92)';
  ctx.beginPath();
  ctx.roundRect(88, 246, 470, 62, 31);
  ctx.fill();
  ctx.fillStyle = '#FFF8EE';
  ctx.font = 'bold 28px YuantiSC';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('5 分钟手绘哄睡绘本 · 轻柔晚安版', 323, 278);

  const out = path.join(projectDir, 'cover_taozi_5min.png');
  fs.writeFileSync(out, c.toBuffer('image/png'));
  return out;
}

function drawScene(ctx, images, shotObj, t) {
  const sid = shotObj.shot;
  const meta = SCENE_META[sid] || SCENE_META[1];
  const img = images[sid] || images[1];
  const dur = Math.max(0.1, shotObj.end - shotObj.start);
  const u = smootherstep((t - shotObj.start) / dur);
  const zoom = lerp(meta.z0, meta.z1, u);
  const panX = lerp(meta.px0, meta.px1, u);
  const panY = lerp(meta.py0, meta.py1, u);

  drawCoverImage(ctx, img, zoom, panX, panY);
  drawGlowAnchors(ctx, t, meta.glow, sid >= 7 ? 0.85 : 1.0);
  drawParticles(ctx, t, meta.mode, sid === 8 ? 0.65 : 0.9);
  if (meta.breathCue) drawSoftBreathCue(ctx, t, sid);
}

async function main() {
  const images = {};
  for (const [sid, meta] of Object.entries(SCENE_META)) {
    const p = path.join(platesDir, meta.file);
    if (!fs.existsSync(p)) throw new Error(`Missing storybook plate: ${p}`);
    images[Number(sid)] = await loadImage(p);
  }

  const coverPath = await renderCover(images[1]);
  const qcDir = path.join(projectDir, 'qc_frames');
  fs.mkdirSync(qcDir, { recursive: true });

  const silentPath = path.join(projectDir, 'silent.mp4');
  const canvas = createCanvas(W, H);
  const ctx = canvas.getContext('2d');
  const prevCanvas = createCanvas(W, H);
  const pctx = prevCanvas.getContext('2d');

  const ff = spawn('ffmpeg', [
    '-y', '-v', 'error',
    '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-r', String(FPS),
    '-i', '-',
    '-c:v', 'libx264', '-preset', 'fast', '-crf', '19', '-pix_fmt', 'yuv420p',
    silentPath,
  ], { stdio: ['pipe', 'inherit', 'inherit'] });

  const transDur = 2.2;
  const qcTargets = new Map(
    shots.map(s => [Math.round((s.start + (s.end - s.start) * 0.52) * FPS), `shot_${s.shot}`])
  );

  for (let f = 0; f < totalFrames; f++) {
    const t = f / FPS;
    const idx = shots.findIndex(s => t >= s.start && t < s.end);
    const activeIdx = idx >= 0 ? idx : shots.length - 1;
    const active = shots[activeIdx];
    const localT = t - active.start;

    if (activeIdx > 0 && localT < transDur) {
      drawScene(pctx, images, shots[activeIdx - 1], t);
      drawScene(ctx, images, active, t);
      ctx.save();
      ctx.globalAlpha = 1 - smootherstep(localT / transDur);
      ctx.drawImage(prevCanvas, 0, 0);
      ctx.restore();
    } else {
      drawScene(ctx, images, active, t);
    }

    // Shared soft vignette
    ctx.drawImage(vigCanvas, 0, 0);

    // Progressive gentle bedtime dimming across final 95s (~35% softer)
    if (t > duration - 95) {
      const dimU = smootherstep((t - (duration - 95)) / 85);
      ctx.fillStyle = `rgba(8, 10, 26, ${dimU * 0.36})`;
      ctx.fillRect(0, 0, W, H);
    }
    // Gentle fade-out curtain over last 8s
    if (t > duration - 8.0) {
      const fadeU = smootherstep((t - (duration - 8.0)) / 7.8);
      ctx.fillStyle = `rgba(6, 8, 18, ${fadeU * 0.90})`;
      ctx.fillRect(0, 0, W, H);
    }

    drawOpeningTitle(ctx, t);
    drawBedtimeCaption(ctx, t);

    if (qcTargets.has(f)) {
      fs.writeFileSync(
        path.join(qcDir, `${qcTargets.get(f)}_${t.toFixed(1)}s.png`),
        canvas.toBuffer('image/png')
      );
    }

    const raw = canvas.data();
    if (!ff.stdin.write(raw)) await new Promise(r => ff.stdin.once('drain', r));
  }

  ff.stdin.end();
  const code = await new Promise(r => ff.on('close', r));
  if (code !== 0) throw new Error(`ffmpeg exited with code ${code}`);
  console.log(JSON.stringify({ silentPath, coverPath, frames: totalFrames, fps: FPS, duration }));
}

main().catch(err => { console.error(err); process.exit(1); });
