import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createCanvas, GlobalFonts } from '@napi-rs/canvas';
import { drawAJu, drawAJuHead, drawAJuInBed, IP_PALETTE } from '../../assets/ip/a_ju.mjs';

const outDir = path.dirname(fileURLToPath(import.meta.url));
GlobalFonts.registerFromPath(
  '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/4a418d1fa4860652a3241e8ee457806c8557fc64.asset/AssetData/Yuanti.ttc',
  'YuantiSC'
);
GlobalFonts.registerFromPath(
  '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/a3c69464b629577766c23bcdb12ffbfe3759b923.asset/AssetData/Hanzipen.ttc',
  'HanziPenSC'
);

const W = 1920, H = 1080;
const canvas = createCanvas(W, H);
const ctx = canvas.getContext('2d');

// Warm studio parchment backdrop
const bg = ctx.createLinearGradient(0, 0, W, H);
bg.addColorStop(0, '#F9F2E5');
bg.addColorStop(1, '#EADCC3');
ctx.fillStyle = bg;
ctx.fillRect(0, 0, W, H);

// Subtle grid dots
ctx.fillStyle = 'rgba(130, 108, 82, 0.14)';
for (let x = 48; x < W; x += 48) {
  for (let y = 48; y < H; y += 48) {
    ctx.beginPath();
    ctx.arc(x, y, 2, 0, Math.PI * 2);
    ctx.fill();
  }
}

// Header
ctx.fillStyle = IP_PALETTE.ink;
ctx.font = 'bold 56px YuantiSC';
ctx.fillText('原创 IP 设定卡 · 「阿橘 · A-Ju」', 86, 102);
ctx.fillStyle = '#6E5A47';
ctx.font = '28px YuantiSC';
ctx.fillText('焦糖橘针织帽 · 缺口猫耳 · 琥珀金圆框镜 · 鼠尾草绿连帽衫 · 零生图 API 纯代码骨骼', 86, 148);

// Main full-body hero left
drawAJu(ctx, 320, 915, 1.48, { t: 0.4, expr: 'happy', pose: 'wave', pomSway: 0.35 });
ctx.fillStyle = '#5B493A';
ctx.font = 'bold 28px YuantiSC';
ctx.textAlign = 'center';
ctx.fillText('标准全身立绘（可换姿势/动态口型）', 320, 990);

// Color swatches strip
const swatches = [
  ['冷帽主色', IP_PALETTE.beanie],
  ['琥珀镜框', IP_PALETTE.glasses],
  ['卫衣墨绿', IP_PALETTE.hoodie],
  ['米白瓷肌', IP_PALETTE.cream],
  ['暖棕墨线', IP_PALETTE.ink],
];
swatches.forEach(([label, col], i) => {
  const sx = 670 + i * 225;
  ctx.fillStyle = col;
  ctx.beginPath();
  ctx.roundRect(sx, 200, 195, 58, 14);
  ctx.fill();
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.fillStyle = '#3B2F26';
  ctx.font = 'bold 22px YuantiSC';
  ctx.textAlign = 'left';
  ctx.fillText(`${label} ${col}`, sx + 6, 286);
});

// 4 Expression heads right
const exprs = [
  { name: '清醒/失眠 awake', expr: 'awake', lookX: 0.4, lensAlert: 0, sweat: false },
  { name: '警报/崩溃 panic', expr: 'panic', lookX: 0, lensAlert: 0.85, sweat: true },
  { name: '思考/吐槽 thinking', expr: 'thinking', lookX: 0.5, lensAlert: 0, sweat: false },
  { name: '安睡/松弛 sleeping', expr: 'sleeping', lookX: 0, lensAlert: 0, sweat: false },
];
exprs.forEach((e, i) => {
  const col = i % 2, row = Math.floor(i / 2);
  const cx = 860 + col * 380;
  const cy = 485 + row * 310;
  ctx.fillStyle = 'rgba(255,255,255,0.58)';
  ctx.beginPath();
  ctx.roundRect(cx - 165, cy - 135, 330, 275, 24);
  ctx.fill();
  ctx.strokeStyle = 'rgba(36,27,23,0.16)';
  ctx.lineWidth = 2.5;
  ctx.stroke();

  ctx.save();
  ctx.translate(cx, cy - 4);
  ctx.scale(0.76, 0.76);
  drawAJuHead(ctx, { t: 0.4, ...e, talk: e.expr === 'panic' ? 0.8 : 0 });
  ctx.restore();

  ctx.fillStyle = IP_PALETTE.ink;
  ctx.font = 'bold 24px YuantiSC';
  ctx.textAlign = 'center';
  ctx.fillText(e.name, cx, cy + 122);
});

// In-bed mini preview bottom right corner
ctx.save();
ctx.translate(1660, 882);
drawAJuInBed(ctx, 0, 0, 0.58, { t: 0.2, expr: 'sleeping' });
ctx.restore();
ctx.fillStyle = IP_PALETTE.ink;
ctx.font = 'bold 24px YuantiSC';
ctx.textAlign = 'center';
ctx.fillText('专属卧床枕头绑定', 1660, 990);

const modelPath = path.join(outDir, 'aju_model_sheet.png');
fs.writeFileSync(modelPath, canvas.toBuffer('image/png'));
console.log(JSON.stringify({ modelPath }));
