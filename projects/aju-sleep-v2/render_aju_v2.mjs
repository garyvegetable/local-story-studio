import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { createCanvas, GlobalFonts } from '@napi-rs/canvas';
import { drawAJu, drawAJuInBed, IP_PALETTE } from '../../assets/ip/a_ju.mjs';

const projectDir = path.dirname(fileURLToPath(import.meta.url));
const timings = JSON.parse(fs.readFileSync(path.join(projectDir, 'timings.json'), 'utf8'));
const rmsData = JSON.parse(fs.readFileSync(path.join(projectDir, 'rms.json'), 'utf8'));

GlobalFonts.registerFromPath(
  '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/4a418d1fa4860652a3241e8ee457806c8557fc64.asset/AssetData/Yuanti.ttc',
  'YuantiSC'
);
GlobalFonts.registerFromPath(
  '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/a3c69464b629577766c23bcdb12ffbfe3759b923.asset/AssetData/Hanzipen.ttc',
  'HanziPenSC'
);

const W = 1920, H = 1080, FPS = 30;
const duration = timings.duration;
const totalFrames = Math.ceil(duration * FPS);
const shots = timings.shots;
const byShot = Object.fromEntries(shots.map(s => [s.shot, s]));
const words = timings.words;
const captions = timings.captions;

const joined = [];
const charStarts = [];
for (const w of words) {
  const s = w.clean || String(w.word || '');
  for (let i = 0; i < s.length; i++) {
    joined.push(s[i]);
    charStarts.push(w.start + ((w.end - w.start) * i) / Math.max(1, s.length));
  }
}
const fullChars = joined.join('');
const wordTime = (sub, fb) => {
  const idx = fullChars.indexOf(sub);
  return idx >= 0 ? charStarts[idx] : fb;
};

const T = {
  clockFlip: wordTime('十一点', 0.67),
  awakeSnap: wordTime('清醒', 4.23),
  examSlam: wordTime('考核', 9.49),
  alarmHit: wordTime('警报', 11.50),
  heartFast: wordTime('心跳', 13.86),
  noForce: wordTime('不', 18.39),
  sleepyDrift: wordTime('困意', 19.98),
};

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, u) => a + (b - a) * u;
const easeOutCubic = u => 1 - Math.pow(1 - clamp(u), 3);
const easeInOutCubic = u => {
  u = clamp(u);
  return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
};
const easeOutBack = u => {
  u = clamp(u);
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
};
const easeOutElastic = u => {
  u = clamp(u);
  if (u === 0 || u === 1) return u;
  return Math.pow(2, -10 * u) * Math.sin((u * 10 - 0.75) * ((2 * Math.PI) / 3)) + 1;
};

// Procedural warm paper/film grain tile (precomputed once for zero perf overhead)
const grainCanvas = createCanvas(256, 256);
const gctx = grainCanvas.getContext('2d');
const gimg = gctx.createImageData(256, 256);
let seed = 4219;
const rand = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
for (let i = 0; i < gimg.data.length; i += 4) {
  const v = 128 + (rand() - 0.5) * 90;
  gimg.data[i] = v;
  gimg.data[i + 1] = v - 3;
  gimg.data[i + 2] = v - 8;
  gimg.data[i + 3] = 16;
}
gctx.putImageData(gimg, 0, 0);

function drawGrainAndVignette(ctx, t, dark = true) {
  ctx.save();
  const pat = ctx.createPattern(grainCanvas, 'repeat');
  const ox = Math.floor((t * 17) % 64);
  const oy = Math.floor((t * 23) % 64);
  ctx.translate(-ox, -oy);
  ctx.fillStyle = pat;
  ctx.fillRect(0, 0, W + 128, H + 128);
  ctx.restore();

  const vig = ctx.createRadialGradient(W / 2, H / 2, H * 0.36, W / 2, H / 2, W * 0.68);
  vig.addColorStop(0, 'rgba(0,0,0,0)');
  vig.addColorStop(1, dark ? 'rgba(6,8,18,0.48)' : 'rgba(92,66,40,0.20)');
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, W, H);
}

// Natural periodic blink envelope
function getBlink(t, phase = 0) {
  const p = (t + phase) % 3.4;
  if (p > 3.16 && p < 3.32) return Math.sin(((p - 3.16) / 0.16) * Math.PI);
  return 0;
}

// Smooth audio-reactive RMS level
function getRMS(t) {
  const i = clamp(Math.floor(t * rmsData.fps), 0, rmsData.values.length - 1);
  return rmsData.values[i] || 0;
}

function drawBadge(ctx, text, cx, cy, bgColor, fgColor = '#FFF9EE', fontSize = 36, scale = 1, rot = 0) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rot);
  ctx.scale(scale, scale);
  ctx.font = `bold ${fontSize}px YuantiSC`;
  const m = ctx.measureText(text);
  const bw = m.width + 54;
  const bh = fontSize + 30;
  ctx.fillStyle = 'rgba(0,0,0,0.22)';
  ctx.beginPath();
  ctx.roundRect(-bw / 2 + 4, -bh / 2 + 7, bw, bh, bh / 2);
  ctx.fill();
  ctx.fillStyle = bgColor;
  ctx.beginPath();
  ctx.roundRect(-bw / 2, -bh / 2, bw, bh, bh / 2);
  ctx.fill();
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = 4;
  ctx.stroke();
  ctx.fillStyle = fgColor;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, 0, 2);
  ctx.restore();
}

// Pre-seeded stars/dust particles
const STARS = Array.from({ length: 42 }, (_, i) => ({
  x: (Math.sin(i * 19.7) * 0.5 + 0.5) * W,
  y: (Math.cos(i * 13.3) * 0.5 + 0.5) * H * 0.72,
  r: 1.5 + (i % 4) * 0.9,
  ph: i * 1.1,
}));

// ===================== SCENE 1: Midnight Bedroom (23:59) =====================
function renderScene1(ctx, t, localT, talk) {
  // Subtle slow cinematic push-in
  const camScale = 1 + easeInOutCubic(localT / 5.2) * 0.045;
  ctx.save();
  ctx.translate(W / 2, H / 2);
  ctx.scale(camScale, camScale);
  ctx.translate(-W / 2, -H / 2);

  // Midnight indigo wall gradient
  const bg = ctx.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, '#141B33');
  bg.addColorStop(0.55, '#202B4F');
  bg.addColorStop(1, '#1A203A');
  ctx.fillStyle = bg;
  ctx.fillRect(-60, -60, W + 120, H + 120);

  // Subtle wallpaper vertical stripes
  ctx.fillStyle = 'rgba(255,255,255,0.025)';
  for (let x = 0; x < W; x += 68) ctx.fillRect(x, 0, 28, H);

  // Wooden floor & baseboard
  ctx.fillStyle = '#2B222A';
  ctx.fillRect(0, 818, W, H - 818);
  ctx.fillStyle = '#3B2F37';
  ctx.fillRect(0, 804, W, 18);

  // Bedroom window with starry night sky + crescent moon + drifting cloud
  ctx.save();
  ctx.beginPath();
  ctx.roundRect(140, 128, 430, 390, 26);
  const sky = ctx.createLinearGradient(140, 128, 570, 518);
  sky.addColorStop(0, '#0D132B');
  sky.addColorStop(1, '#253966');
  ctx.fillStyle = sky;
  ctx.fill();
  ctx.clip();
  for (const s of STARS) {
    const sx = 140 + (s.x % 430);
    const sy = 128 + (s.y % 300);
    const tw = 0.45 + 0.55 * Math.sin(t * 2.5 + s.ph);
    ctx.fillStyle = `rgba(255, 245, 200, ${tw})`;
    ctx.beginPath();
    ctx.arc(sx, sy, s.r, 0, Math.PI * 2);
    ctx.fill();
  }
  // True transparent crescent moon (zero dark cutout halo!)
  const mg = ctx.createRadialGradient(465, 222, 16, 465, 222, 110);
  mg.addColorStop(0, 'rgba(255, 232, 160, 0.45)');
  mg.addColorStop(1, 'rgba(255, 232, 160, 0)');
  ctx.fillStyle = mg;
  ctx.beginPath();
  ctx.arc(465, 222, 110, 0, Math.PI * 2);
  ctx.fill();
  ctx.save();
  ctx.fillStyle = '#FFE7A3';
  ctx.beginPath();
  ctx.arc(465, 222, 42, -0.58, Math.PI + 0.92, false);
  ctx.arc(482, 212, 34, Math.PI + 0.56, -0.22, true);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
  // Drifting clouds
  const cx1 = 220 + ((t * 14) % 480) - 90;
  ctx.fillStyle = 'rgba(130, 155, 205, 0.28)';
  ctx.beginPath();
  ctx.ellipse(cx1, 370, 82, 24, 0, 0, Math.PI * 2);
  ctx.ellipse(cx1 - 28, 355, 42, 22, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
  // Window frame & mullions
  ctx.strokeStyle = '#4A3832';
  ctx.lineWidth = 14;
  ctx.beginPath();
  ctx.roundRect(140, 128, 430, 390, 26);
  ctx.stroke();
  ctx.lineWidth = 8;
  ctx.beginPath();
  ctx.moveTo(355, 128); ctx.lineTo(355, 518);
  ctx.moveTo(140, 330); ctx.lineTo(570, 330);
  ctx.stroke();

  // Warm bedside lamp & amber pool
  const lampGlow = ctx.createRadialGradient(1480, 420, 30, 1480, 480, 560);
  lampGlow.addColorStop(0, 'rgba(255, 186, 86, 0.42)');
  lampGlow.addColorStop(0.55, 'rgba(255, 142, 64, 0.14)');
  lampGlow.addColorStop(1, 'rgba(255, 142, 64, 0)');
  ctx.fillStyle = lampGlow;
  ctx.fillRect(880, 0, 1040, 1080);

  // Nightstand
  ctx.fillStyle = '#5B3D2C';
  ctx.beginPath();
  ctx.roundRect(1240, 560, 420, 260, 20);
  ctx.fill();
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = 6;
  ctx.stroke();
  ctx.fillStyle = '#482F22';
  ctx.beginPath();
  ctx.roundRect(1275, 610, 350, 82, 12);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = '#E6A83A';
  ctx.beginPath();
  ctx.arc(1450, 651, 10, 0, Math.PI * 2);
  ctx.fill();

  // Bedside lamp
  ctx.fillStyle = '#D9A760';
  ctx.fillRect(1545, 430, 18, 132);
  ctx.beginPath();
  ctx.moveTo(1480, 438);
  ctx.lineTo(1512, 326);
  ctx.lineTo(1596, 326);
  ctx.lineTo(1628, 438);
  ctx.closePath();
  ctx.fillStyle = '#FFE4A3';
  ctx.fill();
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = 5;
  ctx.stroke();

  // Digital bedside clock (flips 23:58 -> 23:59 right on "十一点五十九"!)
  const flipped = t >= T.clockFlip;
  const clkShake = flipped && t < T.clockFlip + 0.35 ? Math.sin(t * 70) * 6 : 0;
  const clockStr = flipped ? '23:59' : '23:58';
  ctx.save();
  ctx.translate(1375 + clkShake, 488);
  // Subtle red CRT glow behind clock
  const cg = ctx.createRadialGradient(0, 0, 18, 0, 0, 165);
  cg.addColorStop(0, flipped ? 'rgba(255, 78, 78, 0.35)' : 'rgba(120, 210, 255, 0.25)');
  cg.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = cg;
  ctx.beginPath();
  ctx.arc(0, 0, 165, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = '#181B24';
  ctx.beginPath();
  ctx.roundRect(-124, -64, 248, 128, 22);
  ctx.fill();
  ctx.strokeStyle = flipped ? '#FF6B5E' : '#4C566E';
  ctx.lineWidth = 6;
  ctx.stroke();
  ctx.font = 'bold 74px YuantiSC';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = flipped ? '#FF5E5B' : '#8CE2FF';
  ctx.fillText(clockStr, 0, 4);
  ctx.restore();

  // A-Ju resting solidly on real pillow in bed!
  const snap = t >= T.awakeSnap - 0.12;
  drawAJuInBed(ctx, 640, 725, 1.32, {
    t,
    expr: snap ? 'awake' : 'sleepy',
    lookX: 0.75,
    lookY: -0.2,
    talk,
    blink: snap ? 0 : getBlink(t, 0.4),
    pomSway: Math.sin(t * 2.2) * 0.22,
    lensAlert: snap ? clamp((t - (T.awakeSnap - 0.12)) * 2.2, 0, 0.45) : 0,
    sweat: snap,
    rimColor: 'rgba(255, 200, 120, 0.42)',
  });

  // Electric "WIDE AWAKE!" zaps popping right on "越清醒"
  if (snap) {
    const p = easeOutBack((t - (T.awakeSnap - 0.12)) / 0.35);
    ctx.save();
    ctx.translate(470, 410);
    ctx.scale(p, p);
    ctx.strokeStyle = '#FFCC5C';
    ctx.lineWidth = 8;
    ctx.lineCap = 'round';
    for (const [dx, dy, ang] of [[-52, 8, -0.5], [0, -28, 0], [58, 0, 0.48]]) {
      ctx.save();
      ctx.translate(dx, dy);
      ctx.rotate(ang);
      ctx.beginPath();
      ctx.moveTo(0, -18); ctx.lineTo(0, 18);
      ctx.stroke();
      ctx.restore();
    }
    ctx.restore();
  }

  // Editorial Hook Headline at top center
  const hScale = easeOutBack((localT - 0.08) / 0.45);
  ctx.save();
  ctx.translate(W / 2, 138);
  ctx.scale(hScale, hScale);
  ctx.font = 'bold 66px YuantiSC';
  ctx.textAlign = 'center';
  ctx.lineWidth = 10;
  ctx.strokeStyle = '#121829';
  ctx.strokeText('越想睡着，大脑越清醒？', 0, 0);
  ctx.fillStyle = '#FFF5DF';
  ctx.fillText('越想睡着，大脑越清醒？', 0, 0);
  ctx.restore();

  if (flipped) {
    const bSc = easeOutBack((t - T.clockFlip) / 0.38);
    drawBadge(ctx, '凌晨倒计时开始', 1320, 368, '#EE5E4B', '#FFF9EE', 26, bSc, -0.05);
  }

  ctx.restore();
  drawGrainAndVignette(ctx, t, true);
}

// ===================== SCENE 2: Sleep Turned Into KPI =====================
function renderScene2(ctx, t, localT, talk) {
  // Warm editorial studio parchment
  const bg = ctx.createLinearGradient(0, 0, W, H);
  bg.addColorStop(0, '#FBF4E7');
  bg.addColorStop(1, '#EADBC0');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Subtle scrolling dot grid
  const off = (t * 16) % 52;
  ctx.fillStyle = 'rgba(130, 102, 74, 0.14)';
  for (let x = -52 + off; x < W + 52; x += 52) {
    for (let y = 32; y < H; y += 52) {
      ctx.beginPath();
      ctx.arc(x, y, 2.2, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // Slam micro-shake on "考核"
  const shakeAmt = t >= T.examSlam && t < T.examSlam + 0.32 ? (1 - (t - T.examSlam) / 0.32) * 14 : 0;
  ctx.save();
  ctx.translate(Math.sin(t * 95) * shakeAmt, Math.cos(t * 82) * shakeAmt * 0.6);

  // Headline
  const hs = easeOutBack(localT / 0.42);
  ctx.save();
  ctx.translate(W / 2, 128);
  ctx.scale(hs, hs);
  ctx.font = 'bold 64px YuantiSC';
  ctx.textAlign = 'center';
  ctx.fillStyle = IP_PALETTE.ink;
  ctx.fillText('你把「睡觉」变成了 KPI', 0, 0);
  ctx.restore();

  // Left card: Cozy sage card "本来是休息"
  const lIn = easeOutBack((localT - 0.15) / 0.45);
  ctx.save();
  ctx.translate(415, 455);
  ctx.scale(lIn, lIn);
  ctx.rotate(-0.025);
  ctx.fillStyle = 'rgba(38, 77, 69, 0.16)';
  ctx.beginPath();
  ctx.roundRect(-245 + 10, -170 + 14, 490, 340, 34);
  ctx.fill();
  ctx.fillStyle = '#E5F2EC';
  ctx.beginPath();
  ctx.roundRect(-245, -170, 490, 340, 34);
  ctx.fill();
  ctx.strokeStyle = IP_PALETTE.hoodie;
  ctx.lineWidth = 7;
  ctx.stroke();

  // Soft crescent icon
  ctx.fillStyle = '#538E80';
  ctx.beginPath();
  ctx.arc(0, -68, 44, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#E5F2EC';
  ctx.beginPath();
  ctx.arc(18, -76, 38, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = '#244A42';
  ctx.font = 'bold 46px YuantiSC';
  ctx.textAlign = 'center';
  ctx.fillText('本来是休息', 0, 34);
  ctx.fillStyle = '#577B72';
  ctx.font = '28px YuantiSC';
  ctx.fillText('顺其自然 · 自动关机', 0, 92);
  ctx.restore();

  // Elastic curved arrow transforming left -> right
  const aProg = easeOutCubic((localT - 0.7) / 0.55);
  if (aProg > 0.01) {
    ctx.save();
    ctx.strokeStyle = IP_PALETTE.beanie;
    ctx.lineWidth = 11;
    ctx.lineCap = 'round';
    ctx.beginPath();
    const ax0 = 695, ax1 = lerp(695, 1020, aProg);
    ctx.moveTo(ax0, 455);
    ctx.quadraticCurveTo((ax0 + ax1) / 2, 395, ax1, 455);
    ctx.stroke();
    if (aProg > 0.85) {
      ctx.beginPath();
      ctx.moveTo(990, 424);
      ctx.lineTo(1026, 455);
      ctx.lineTo(990, 486);
      ctx.stroke();
    }
    ctx.restore();
  }

  // Right card: Coral KPI clipboard "倒计时考核"
  const rIn = easeOutBack((localT - 0.95) / 0.45);
  ctx.save();
  ctx.translate(1410, 465);
  ctx.scale(rIn, rIn);
  ctx.rotate(0.025);
  ctx.fillStyle = 'rgba(130, 35, 25, 0.16)';
  ctx.beginPath();
  ctx.roundRect(-275 + 12, -205 + 16, 550, 420, 30);
  ctx.fill();
  ctx.fillStyle = '#FFF9F2';
  ctx.beginPath();
  ctx.roundRect(-275, -205, 550, 420, 30);
  ctx.fill();
  ctx.strokeStyle = '#DC4B3E';
  ctx.lineWidth = 7;
  ctx.stroke();

  // Clipboard clip at top
  ctx.fillStyle = '#D99B38';
  ctx.beginPath();
  ctx.roundRect(-95, -234, 190, 56, 16);
  ctx.fill();
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = 5;
  ctx.stroke();

  // Live ticking countdown!
  const secsLeft = Math.max(0, 5 * 3600 + 20 * 60 - Math.floor(localT * 1.4));
  const hh = String(Math.floor(secsLeft / 3600)).padStart(2, '0');
  const mm = String(Math.floor((secsLeft % 3600) / 60)).padStart(2, '0');
  const ss = String(secsLeft % 60).padStart(2, '0');
  ctx.fillStyle = '#DC4B3E';
  ctx.font = 'bold 50px YuantiSC';
  ctx.textAlign = 'center';
  ctx.fillText('倒计时考核', 0, -108);

  ctx.fillStyle = '#241B17';
  ctx.font = 'bold 62px YuantiSC';
  ctx.fillText(`${hh}:${mm}:${ss}`, 0, -24);

  // Stress progress bar filling up
  const barU = clamp((localT - 0.9) / 3.8);
  ctx.fillStyle = '#F2DDD8';
  ctx.beginPath();
  ctx.roundRect(-205, 36, 410, 32, 16);
  ctx.fill();
  ctx.fillStyle = '#E84F3D';
  ctx.beginPath();
  ctx.roundRect(-205, 36, 410 * barU, 32, 16);
  ctx.fill();

  ctx.fillStyle = '#6D564A';
  ctx.font = '28px YuantiSC';
  ctx.fillText('☐ 立刻睡着   ☐ 禁止胡思乱想', 0, 126);

  // Rubber stamp SLAM cleanly on lower-right clipboard corner (ZERO overlap with title, digits, or checklist!)
  if (t >= T.examSlam - 0.05) {
    const sp = easeOutBack((t - (T.examSlam - 0.05)) / 0.22);
    const stSc = lerp(2.0, 1.0, clamp(sp));
    ctx.save();
    ctx.translate(185, 184);
    ctx.rotate(-0.14);
    ctx.scale(stSc, stSc);
    ctx.fillStyle = 'rgba(220, 48, 38, 0.96)';
    ctx.beginPath();
    ctx.roundRect(-84, -29, 168, 58, 11);
    ctx.fill();
    ctx.strokeStyle = '#FFF3EC';
    ctx.lineWidth = 3.8;
    ctx.stroke();
    ctx.fillStyle = '#FFF9F0';
    ctx.font = 'bold 31px YuantiSC';
    ctx.textBaseline = 'middle';
    ctx.fillText('未完成！', 0, 2);
    ctx.restore();
  }
  ctx.restore();

  // Standing expressive A-Ju centered neatly between the two cards!
  const panicked = t >= T.examSlam - 0.1;
  drawAJu(ctx, 895, 902, 1.06, {
    t,
    pose: panicked ? 'panic' : 'pointRight',
    expr: panicked ? 'panic' : 'thinking',
    lookX: 0.7,
    lookY: -0.25,
    talk,
    blink: panicked ? 0 : getBlink(t, 1.1),
    pomSway: Math.sin(t * (panicked ? 14 : 3)) * (panicked ? 0.55 : 0.25),
    sweat: true,
    lensAlert: panicked ? 0.55 : 0,
    rimColor: 'rgba(255, 240, 200, 0.5)',
  });

  ctx.restore();
  drawGrainAndVignette(ctx, t, false);
}

// ===================== SCENE 3: Brain Hits Alert Mode =====================
function renderScene3(ctx, t, localT, talk) {
  // Dramatic plum-crimson control room
  const bg = ctx.createRadialGradient(W * 0.36, H * 0.42, 80, W / 2, H / 2, W * 0.78);
  bg.addColorStop(0, '#441B2E');
  bg.addColorStop(0.55, '#251428');
  bg.addColorStop(1, '#120C19');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Rotating subtle warning beacon cones
  const alertPower = easeOutCubic((t - (T.alarmHit - 0.25)) / 0.5);
  ctx.save();
  ctx.translate(W / 2, -60);
  const bAng = Math.sin(t * 2.8) * 0.42;
  ctx.rotate(bAng);
  const coneG = ctx.createLinearGradient(0, 0, 0, 1100);
  coneG.addColorStop(0, `rgba(255, 76, 76, ${0.18 + alertPower * 0.16})`);
  coneG.addColorStop(1, 'rgba(255, 76, 76, 0)');
  ctx.fillStyle = coneG;
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(-320, 1200);
  ctx.lineTo(320, 1200);
  ctx.closePath();
  ctx.fill();
  ctx.restore();

  // Headline
  ctx.save();
  ctx.translate(W / 2, 128);
  ctx.font = 'bold 64px YuantiSC';
  ctx.textAlign = 'center';
  ctx.fillStyle = '#FF766C';
  ctx.shadowColor = 'rgba(255,60,60,0.45)';
  ctx.shadowBlur = 24;
  ctx.fillText('大脑拉响：清醒警报！', 0, 0);
  ctx.restore();

  // Left: Analog Semicircular Alert Gauge sweeping 20% -> 100%
  const gx = 485, gy = 590, gr = 255;
  const sweepU = easeOutElastic((t - (T.alarmHit - 0.4)) / 1.15);
  const pct = lerp(0.22, 1.0, clamp(sweepU, 0, 1.08));
  const needleAng = Math.PI + clamp(pct, 0, 1.04) * Math.PI;

  ctx.save();
  // Gauge panel backdrop
  ctx.fillStyle = 'rgba(18, 12, 26, 0.72)';
  ctx.beginPath();
  ctx.roundRect(140, 235, 690, 480, 34);
  ctx.fill();
  ctx.strokeStyle = 'rgba(255, 110, 100, 0.42)';
  ctx.lineWidth = 4;
  ctx.stroke();

  // Track segments (green -> amber -> crimson)
  const segs = [
    [Math.PI, Math.PI * 1.38, '#4FD1A5'],
    [Math.PI * 1.40, Math.PI * 1.72, '#FFCC5C'],
    [Math.PI * 1.74, Math.PI * 2.0, '#FF4D4D'],
  ];
  ctx.lineWidth = 38;
  ctx.lineCap = 'round';
  for (const [a0, a1, col] of segs) {
    ctx.strokeStyle = col;
    ctx.beginPath();
    ctx.arc(gx, gy, gr, a0, a1);
    ctx.stroke();
  }
  // Glowing needle
  ctx.save();
  ctx.translate(gx, gy);
  ctx.rotate(needleAng);
  ctx.shadowColor = 'rgba(255,80,80,0.75)';
  ctx.shadowBlur = 18;
  ctx.strokeStyle = '#FFF5EC';
  ctx.lineWidth = 14;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(gr - 26, 0);
  ctx.stroke();
  ctx.restore();

  ctx.fillStyle = '#FF5D57';
  ctx.beginPath();
  ctx.arc(gx, gy, 24, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = '#FFF5EC';
  ctx.lineWidth = 6;
  ctx.stroke();

  ctx.fillStyle = '#FFF6EC';
  ctx.font = 'bold 54px YuantiSC';
  ctx.textAlign = 'center';
  ctx.fillText(`警觉度 ${Math.round(clamp(pct, 0, 1) * 100)}%`, gx, 672);
  ctx.restore();

  // Right: Scrolling Phosphor EKG Monitor
  const fastBeat = t >= T.heartFast - 0.1;
  const freq = fastBeat ? 11.5 : 6.0;
  ctx.save();
  ctx.fillStyle = 'rgba(14, 20, 30, 0.82)';
  ctx.beginPath();
  ctx.roundRect(1080, 235, 700, 360, 32);
  ctx.fill();
  ctx.strokeStyle = 'rgba(255, 100, 100, 0.45)';
  ctx.lineWidth = 4;
  ctx.stroke();

  // Subtle scope grid
  ctx.strokeStyle = 'rgba(255, 120, 120, 0.12)';
  ctx.lineWidth = 2;
  for (let x = 1130; x < 1760; x += 56) {
    ctx.beginPath(); ctx.moveTo(x, 255); ctx.lineTo(x, 575); ctx.stroke();
  }
  for (let y = 285; y < 575; y += 56) {
    ctx.beginPath(); ctx.moveTo(1100, y); ctx.lineTo(1760, y); ctx.stroke();
  }

  // Scrolling EKG wave
  ctx.save();
  ctx.beginPath();
  ctx.roundRect(1088, 243, 684, 344, 26);
  ctx.clip();
  ctx.strokeStyle = '#FF5D66';
  ctx.lineWidth = 8;
  ctx.lineJoin = 'round';
  ctx.shadowColor = '#FF384B';
  ctx.shadowBlur = 18;
  ctx.beginPath();
  for (let x = 1090; x <= 1770; x += 6) {
    const phase = ((x * 0.018) - t * (freq * 0.34)) % 1;
    const p = phase < 0 ? phase + 1 : phase;
    let dy = 0;
    if (p > 0.25 && p < 0.32) dy = -26 * Math.sin(((p - 0.25) / 0.07) * Math.PI);
    else if (p >= 0.36 && p < 0.41) dy = 38 * Math.sin(((p - 0.36) / 0.05) * Math.PI);
    else if (p >= 0.41 && p < 0.47) dy = -102 * Math.sin(((p - 0.41) / 0.06) * Math.PI);
    else if (p >= 0.47 && p < 0.53) dy = 60 * Math.sin(((p - 0.47) / 0.06) * Math.PI);
    else if (p >= 0.60 && p < 0.72) dy = -20 * Math.sin(((p - 0.60) / 0.12) * Math.PI);
    const y = 468 + dy;
    if (x === 1090) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.restore();

  // Pulsing Heart Icon + BPM readout
  const beatPulse = 1 + Math.pow(Math.max(0, Math.sin(t * freq)), 6) * 0.22;
  const bpm = Math.round(lerp(72, 118, clamp((t - (T.heartFast - 0.3)) / 1.2)));
  ctx.save();
  ctx.translate(1152, 305);
  ctx.scale(beatPulse, beatPulse);
  ctx.fillStyle = '#FF4D66';
  ctx.beginPath();
  ctx.moveTo(0, 18);
  ctx.bezierCurveTo(-28, -4, -30, -28, 0, -10);
  ctx.bezierCurveTo(30, -28, 28, -4, 0, 18);
  ctx.fill();
  ctx.restore();
  ctx.fillStyle = '#FFE8EA';
  ctx.font = 'bold 42px YuantiSC';
  ctx.textAlign = 'left';
  ctx.fillText(`${bpm} BPM`, 1200, 318);
  ctx.restore();

  // Standing panicked A-Ju front-center with pulsing red glasses reflection!
  drawAJu(ctx, 955, 916, 1.12, {
    t,
    pose: 'panic',
    expr: 'panic',
    talk,
    blink: 0,
    pomSway: Math.sin(t * 18) * 0.62,
    lensAlert: 0.75 + Math.sin(t * 12) * 0.2,
    sweat: true,
    earTwitch: Math.sin(t * 16) * 0.08,
    rimColor: 'rgba(255, 110, 100, 0.58)',
  });

  ctx.restore();
  drawGrainAndVignette(ctx, t, true);
}

// ===================== SCENE 4: Calm Release & Sleep Returns =====================
function renderScene4(ctx, t, localT, talk) {
  // Serene twilight-blue dreamy sanctuary
  const bg = ctx.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, '#16233E');
  bg.addColorStop(0.6, '#263B63');
  bg.addColorStop(1, '#1A2B4B');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Soft glowing golden moon & floating fireflies
  const orbPulse = 0.5 + 0.5 * Math.sin(t * 1.45);
  const halo = ctx.createRadialGradient(1320, 440, 40, 1320, 440, 360 + orbPulse * 70);
  halo.addColorStop(0, 'rgba(255, 224, 150, 0.36)');
  halo.addColorStop(0.5, 'rgba(130, 196, 255, 0.16)');
  halo.addColorStop(1, 'rgba(130, 196, 255, 0)');
  ctx.fillStyle = halo;
  ctx.fillRect(820, 20, 1080, 900);

  for (const s of STARS) {
    const fx = (s.x + Math.sin(t * 0.7 + s.ph) * 28 + W) % W;
    const fy = (s.y + Math.cos(t * 0.55 + s.ph) * 18 + H * 0.8) % (H * 0.8);
    const al = 0.3 + 0.5 * Math.sin(t * 1.8 + s.ph);
    ctx.fillStyle = s.r > 2.8 ? `rgba(255, 222, 140, ${al})` : `rgba(200, 225, 255, ${al * 0.7})`;
    ctx.beginPath();
    ctx.arc(fx, fy, s.r, 0, Math.PI * 2);
    ctx.fill();
  }

  // Headline
  const hs = easeOutBack(localT / 0.45);
  ctx.save();
  ctx.translate(W / 2, 128);
  ctx.scale(hs, hs);
  ctx.font = 'bold 64px YuantiSC';
  ctx.textAlign = 'center';
  ctx.fillStyle = '#FFF5DF';
  ctx.fillText('今晚只做一件事：放过自己', 0, 0);
  ctx.restore();

  // Left: Crumpled/fading "强迫入睡" card crossed out on "不强迫"
  const crossU = easeOutCubic((t - (T.noForce - 0.15)) / 0.4);
  ctx.save();
  ctx.translate(410, 480);
  ctx.rotate(-0.08 - crossU * 0.06);
  ctx.globalAlpha = lerp(0.95, 0.60, crossU);
  ctx.fillStyle = '#333A52';
  ctx.beginPath();
  ctx.roundRect(-210, -110, 420, 220, 26);
  ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,0.28)';
  ctx.lineWidth = 5;
  ctx.stroke();
  ctx.fillStyle = '#D5DCEB';
  ctx.font = 'bold 48px YuantiSC';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('强迫入睡', 0, 0);

  if (crossU > 0.01) {
    ctx.globalAlpha = 1;
    ctx.strokeStyle = '#FF665A';
    ctx.lineWidth = 14;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(-165, -75);
    ctx.lineTo(lerp(-165, 165, crossU), lerp(-75, 75, crossU));
    ctx.stroke();
    if (crossU > 0.5) {
      const c2 = (crossU - 0.5) * 2;
      ctx.beginPath();
      ctx.moveTo(165, -75);
      ctx.lineTo(lerp(165, -165, c2), lerp(-75, 75, c2));
      ctx.stroke();
    }
  }
  ctx.restore();

  // Gentle breathing indicator orb behind bed
  ctx.save();
  ctx.translate(1280, 315);
  const brR = 54 + orbPulse * 14;
  ctx.strokeStyle = `rgba(180, 224, 255, ${0.4 + orbPulse * 0.35})`;
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.arc(0, 0, brR, 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = '#FFE9B2';
  ctx.font = 'bold 28px YuantiSC';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(orbPulse > 0.5 ? '深呼吸' : '慢呼气', 0, 2);
  ctx.restore();

  // Peaceful A-Ju curled soundly on REAL plush pillow!
  drawAJuInBed(ctx, 1280, 725, 1.32, {
    t,
    expr: 'sleeping',
    breath: orbPulse,
    quiltColor: '#4E7AA3',
    quiltLit: '#79A7CE',
    quiltDeep: '#2D4D6B',
    pomSway: Math.sin(t * 1.4) * 0.12,
    rimColor: 'rgba(255, 225, 160, 0.45)',
  });

  // Floating gentle Z z z arcs drifting upwards
  if (t >= T.sleepyDrift - 1.1) {
    const zBase = t - (T.sleepyDrift - 1.1);
    for (let i = 0; i < 3; i++) {
      const cyc = ((zBase * 0.65 + i * 0.33) % 1);
      const zx = 1090 + cyc * 95 + Math.sin(cyc * 5 + i) * 14;
      const zy = 515 - cyc * 145;
      const alpha = Math.sin(cyc * Math.PI);
      const sz = 28 + i * 11;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.fillStyle = '#FFE8A8';
      ctx.font = `bold ${sz}px YuantiSC`;
      ctx.fillText('Z', zx, zy);
      ctx.restore();
    }
  }

  // Soft takeaway pill
  if (localT > 1.2) {
    const pSc = easeOutBack((localT - 1.2) / 0.45);
    drawBadge(ctx, '只闭眼休息 · 困意自然会回来', 410, 685, '#3E7267', '#FFF8EC', 32, pSc, 0);
  }

  drawGrainAndVignette(ctx, t, true);
}

// ===================== Word-Level Karaoke Caption Pill =====================
function drawKaraokeCaption(ctx, t) {
  const cap = captions.find(c => t >= c.start && t <= c.end);
  if (!cap) return;
  const lineWords = words.filter(w => w.start >= cap.start - 0.1 && w.end <= cap.end + 0.15);

  const displayText = cap.text;
  ctx.save();
  ctx.font = 'bold 42px YuantiSC';
  ctx.textBaseline = 'middle';
  const totalW = ctx.measureText(displayText).width;
  const padX = 46, pillH = 78;
  const pillW = totalW + padX * 2;
  const cx = W / 2, cy = 988;

  // Frosted dark pill
  ctx.fillStyle = 'rgba(14, 18, 32, 0.78)';
  ctx.beginPath();
  ctx.roundRect(cx - pillW / 2, cy - pillH / 2, pillW, pillH, pillH / 2);
  ctx.fill();
  ctx.strokeStyle = 'rgba(255, 224, 160, 0.28)';
  ctx.lineWidth = 2.5;
  ctx.stroke();

  // Compute spoken progress ratio across caption text cleanly via matched word timestamps
  let spokenCount = 0;
  let activeLen = 0;
  const normCap = displayText.replace(/[，。！？、：；“”‘’\s]/g, '');
  let elapsedChars = 0;
  for (const w of lineWords) {
    if (t >= w.end) elapsedChars += w.clean.length;
    else if (t >= w.start) {
      elapsedChars += w.clean.length * clamp((t - w.start) / Math.max(0.05, w.end - w.start));
      activeLen = w.clean.length;
    }
  }
  const totalNorm = Math.max(1, normCap.length);
  const ratio = lineWords.length
    ? clamp(elapsedChars / totalNorm)
    : clamp((t - cap.start) / Math.max(0.1, cap.end - cap.start));

  // Render crisp base text + golden highlight clip wipe synced to voice!
  const startX = cx - totalW / 2;
  ctx.textAlign = 'left';
  ctx.fillStyle = 'rgba(255, 250, 240, 0.56)';
  ctx.fillText(displayText, startX, cy + 2);

  ctx.save();
  ctx.beginPath();
  ctx.rect(startX - 4, cy - pillH / 2, totalW * ratio + 6, pillH);
  ctx.clip();
  ctx.fillStyle = '#FFE4A0';
  ctx.fillText(displayText, startX, cy + 2);
  ctx.restore();

  ctx.restore();
}

// ===================== Cover Thumbnail Generator =====================
function renderCover() {
  const c = createCanvas(W, H);
  const ctx = c.getContext('2d');
  const bg = ctx.createRadialGradient(1320, 480, 60, 960, 540, 1280);
  bg.addColorStop(0, '#3D2242');
  bg.addColorStop(0.55, '#1D2542');
  bg.addColorStop(1, '#0F1528');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Giant glowing 23:59 backdrop cleanly clear of headline
  ctx.save();
  ctx.font = 'bold 260px YuantiSC';
  ctx.fillStyle = 'rgba(255, 92, 88, 0.26)';
  ctx.textAlign = 'center';
  ctx.fillText('23:59', 560, 290);
  ctx.restore();

  // Giant expressive A-Ju hero on right (sneakers cleanly framed!)
  drawAJu(ctx, 1390, 1020, 2.08, {
    t: 0.5,
    pose: 'panic',
    expr: 'panic',
    lensAlert: 0.78,
    sweat: true,
    pomSway: 0.4,
    rimColor: 'rgba(255, 196, 120, 0.65)',
  });

  // High-CTR Chinese headline on left
  ctx.textAlign = 'left';
  ctx.lineWidth = 14;
  ctx.strokeStyle = '#120F1C';
  ctx.font = 'bold 138px YuantiSC';
  ctx.strokeText('越想早睡', 110, 465);
  ctx.fillStyle = '#FFF6E6';
  ctx.fillText('越想早睡', 110, 465);

  ctx.font = 'bold 156px YuantiSC';
  ctx.strokeText('越清醒？', 110, 665);
  ctx.fillStyle = '#FFCC5C';
  ctx.fillText('越清醒？', 110, 665);

  drawBadge(ctx, '凌晨失眠心理学 · 阿橘解说', 410, 815, '#EE6C35', '#FFF9EE', 40, 1, -0.02);
  drawGrainAndVignette(ctx, 0, true);

  const coverPath = path.join(projectDir, 'cover_aju_1080p.png');
  fs.writeFileSync(coverPath, c.toBuffer('image/png'));
  return coverPath;
}

// ===================== Main Video Loop =====================
function renderSceneById(ctx, sid, t, talk) {
  const s = byShot[sid];
  const localT = Math.max(0, t - s.start);
  if (sid === 1) renderScene1(ctx, t, localT, talk);
  else if (sid === 2) renderScene2(ctx, t, localT, talk);
  else if (sid === 3) renderScene3(ctx, t, localT, talk);
  else renderScene4(ctx, t, localT, talk);
}

async function main() {
  const coverPath = renderCover();
  const qcDir = path.join(projectDir, 'qc_frames');
  fs.mkdirSync(qcDir, { recursive: true });

  const silentPath = path.join(projectDir, 'silent_v2.mp4');
  const canvas = createCanvas(W, H);
  const ctx = canvas.getContext('2d');
  const prevCanvas = createCanvas(W, H);
  const pctx = prevCanvas.getContext('2d');

  const ff = spawn('ffmpeg', [
    '-y', '-v', 'error',
    '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-r', String(FPS),
    '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
    silentPath,
  ], { stdio: ['pipe', 'inherit', 'inherit'] });

  const qcTimes = [1.2, 4.4, 9.7, 12.1, 20.2];
  const qcMap = new Map(qcTimes.map((qt, i) => [Math.round(qt * FPS), i + 1]));

  const transDur = 0.28;
  for (let f = 0; f < totalFrames; f++) {
    const t = f / FPS;
    const talk = getRMS(t);
    const activeShot = shots.find(s => t >= s.start && t < s.end) || shots[shots.length - 1];
    const sid = activeShot.shot;

    // Smooth cross-dissolve across scene boundaries!
    const localT = t - activeShot.start;
    if (sid > 1 && localT < transDur) {
      renderSceneById(pctx, sid - 1, t, talk);
      renderSceneById(ctx, sid, t, talk);
      const u = easeInOutCubic(localT / transDur);
      ctx.save();
      ctx.globalAlpha = 1 - u;
      ctx.drawImage(prevCanvas, 0, 0);
      ctx.restore();
    } else {
      renderSceneById(ctx, sid, t, talk);
    }

    drawKaraokeCaption(ctx, t);

    if (qcMap.has(f)) {
      const idx = qcMap.get(f);
      fs.writeFileSync(path.join(qcDir, `v2_${idx}_s${sid}_${t.toFixed(1)}s.png`), canvas.toBuffer('image/png'));
    }

    const raw = canvas.data();
    if (!ff.stdin.write(raw)) {
      await new Promise(res => ff.stdin.once('drain', res));
    }
  }

  ff.stdin.end();
  const exitCode = await new Promise(res => ff.on('close', res));
  if (exitCode !== 0) throw new Error(`ffmpeg exited with code ${exitCode}`);

  console.log(JSON.stringify({ silentPath, coverPath, frames: totalFrames, duration }));
}

main().catch(err => {
  console.error(err);
  process.exit(1);
});
