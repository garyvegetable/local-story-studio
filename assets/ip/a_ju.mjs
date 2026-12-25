/**
 * Reusable Original IP Character Module: 「阿橘 · A-Ju」
 * Style: Warm Editorial Cel-Shaded Illustration (zero stickman lines).
 * Engine: @napi-rs/canvas (Skia 2D) — 100% pure code, $0 API cost.
 *
 * Signature silhouette:
 *  - Plump cream-ivory rounded head with subtle peach blush
 *  - Ribbed tangerine-orange knit beanie + swaying cream pom-pom + notched cat ears
 *  - Oversized round brass-gold spectacles with specular reflection & dynamic FX
 *  - Deep sage-teal cozy hoodie with cream inner tee, drawstrings & mitten paws
 *  - Tapered slate trousers & chunky cream/tangerine sneakers
 */

export const IP_PALETTE = {
  ink: '#241B17',
  cream: '#FFF6E6',
  creamShade: '#E6D2B5',
  creamHighlight: '#FFFCF5',
  beanie: '#EE6C35',
  beanieDeep: '#C4471E',
  beanieLit: '#FA935F',
  earInner: '#F39E93',
  glasses: '#E6A83A',
  glassesDeep: '#B3741A',
  hoodie: '#3E7267',
  hoodieDeep: '#264D45',
  hoodieLit: '#5A9486',
  tee: '#FDE8B8',
  pants: '#2F3648',
  pantsDeep: '#1F2432',
  blush: 'rgba(244, 134, 114, 0.48)',
  eyebag: 'rgba(130, 102, 128, 0.42)',
  sweat: '#7BD3F7',
  alertRed: '#FF4B4B',
  gold: '#FFCC5C',
};

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));

function roundRect(ctx, x, y, w, h, r) {
  const rr = Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.arcTo(x + w, y, x + w, y + h, rr);
  ctx.arcTo(x + w, y + h, x, y + h, rr);
  ctx.arcTo(x, y + h, x, y, rr);
  ctx.arcTo(x, y, x + w, y, rr);
  ctx.closePath();
}

function drawInkStroke(ctx, width = 5) {
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = width;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.stroke();
}

/**
 * Draw rounded cat ear poking out of beanie.
 */
function drawEar(ctx, x, y, tilt, flip = 1, twitch = 0, strokeW = 4.5) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(tilt + twitch * flip);
  ctx.scale(flip, 1);

  // Cute ear geometry slightly taller so notch reads clearly
  ctx.beginPath();
  ctx.moveTo(-27, 22);
  ctx.quadraticCurveTo(-28, -32, 3, -49);
  ctx.quadraticCurveTo(30, -30, 26, 20);
  ctx.closePath();
  const g = ctx.createLinearGradient(-10, -40, 20, 20);
  g.addColorStop(0, IP_PALETTE.beanieLit);
  g.addColorStop(0.55, IP_PALETTE.beanie);
  g.addColorStop(1, IP_PALETTE.beanieDeep);
  ctx.fillStyle = g;
  ctx.fill();
  drawInkStroke(ctx, strokeW);

  // Cute notch on outer edge
  ctx.beginPath();
  ctx.moveTo(18, -10);
  ctx.lineTo(10, -6);
  ctx.lineTo(20, 1);
  ctx.fillStyle = IP_PALETTE.beanieDeep;
  ctx.fill();

  // Inner warm coral ear
  ctx.beginPath();
  ctx.moveTo(-12, 12);
  ctx.quadraticCurveTo(-10, -14, 2, -23);
  ctx.quadraticCurveTo(14, -12, 12, 12);
  ctx.closePath();
  ctx.fillStyle = IP_PALETTE.earInner;
  ctx.fill();
  ctx.restore();
}

/**
 * Draw the signature A-Ju head (beanie + ears + glasses + expressive face + mouth).
 * Origin (0,0) = center of face.
 */
export function drawAJuHead(ctx, state = {}) {
  const {
    t = 0,
    expr = 'awake', // awake | sleepy | panic | thinking | calm | sleeping | happy
    lookX = 0,
    lookY = 0,
    talk = 0,       // 0..1 RMS lip envelope
    blink = 0,      // 0..1 eyelid close factor
    pomSway = 0,    // -1..1 secondary spring offset
    lensAlert = 0,  // 0..1 red alarm radar reflection
    sweat = false,
    tilt = 0,
    earTwitch = 0,
    rimColor = 'rgba(255, 224, 170, 0.5)',
  } = state;

  ctx.save();
  ctx.rotate(tilt);

  // --- Ears (behind beanie dome — tall enough to own the silhouette!) ---
  drawEar(ctx, -68, -86, -0.46, -1, earTwitch, 4.6);
  drawEar(ctx, 68, -86, 0.46, 1, earTwitch * 0.7, 4.6);

  // --- Soft head shadow rim ---
  ctx.save();
  ctx.beginPath();
  ctx.ellipse(0, 6, 98, 86, 0, 0, Math.PI * 2);
  const headG = ctx.createRadialGradient(-28, -28, 12, 0, 12, 108);
  headG.addColorStop(0, IP_PALETTE.creamHighlight);
  headG.addColorStop(0.62, IP_PALETTE.cream);
  headG.addColorStop(1, IP_PALETTE.creamShade);
  ctx.fillStyle = headG;
  ctx.fill();

  // Subtle cheek widening silhouette using clip-free rounded bean curve
  ctx.restore();
  ctx.beginPath();
  ctx.moveTo(-98, 12);
  ctx.bezierCurveTo(-102, -52, -58, -86, 0, -86);
  ctx.bezierCurveTo(58, -86, 102, -52, 98, 12);
  ctx.bezierCurveTo(100, 62, 60, 88, 0, 88);
  ctx.bezierCurveTo(-60, 88, -100, 62, -98, 12);
  ctx.closePath();
  ctx.fillStyle = headG;
  ctx.fill();

  // Warm rim highlight inside head
  ctx.save();
  ctx.clip();
  ctx.beginPath();
  ctx.ellipse(-6, -24, 96, 80, 0, 0, Math.PI * 2);
  ctx.strokeStyle = rimColor;
  ctx.lineWidth = 6;
  ctx.stroke();

  // Soft bottom crescent shadow
  ctx.beginPath();
  ctx.ellipse(12, 74, 110, 42, 0, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(128, 98, 86, 0.14)';
  ctx.fill();
  ctx.restore();

  // Head ink outline
  ctx.beginPath();
  ctx.moveTo(-98, 12);
  ctx.bezierCurveTo(-102, -52, -58, -86, 0, -86);
  ctx.bezierCurveTo(58, -86, 102, -52, 98, 12);
  ctx.bezierCurveTo(100, 62, 60, 88, 0, 88);
  ctx.bezierCurveTo(-60, 88, -100, 62, -98, 12);
  ctx.closePath();
  drawInkStroke(ctx, 5);

  // --- Beanie Dome ---
  const traceBeanieDome = () => {
    ctx.beginPath();
    ctx.moveTo(-102, -26);
    ctx.bezierCurveTo(-104, -106, -54, -124, 0, -124);
    ctx.bezierCurveTo(54, -124, 104, -106, 102, -26);
    ctx.quadraticCurveTo(0, -44, -102, -26);
    ctx.closePath();
  };
  ctx.save();
  traceBeanieDome();
  const beanieG = ctx.createLinearGradient(-70, -122, 60, -16);
  beanieG.addColorStop(0, IP_PALETTE.beanieLit);
  beanieG.addColorStop(0.5, IP_PALETTE.beanie);
  beanieG.addColorStop(1, IP_PALETTE.beanieDeep);
  ctx.fillStyle = beanieG;
  ctx.fill();

  // Knit vertical ribs inside beanie dome (re-trace dome path after clip restore!)
  ctx.save();
  ctx.clip();
  ctx.strokeStyle = 'rgba(130, 32, 8, 0.22)';
  ctx.lineWidth = 3;
  for (let i = -4; i <= 4; i++) {
    ctx.beginPath();
    ctx.moveTo(i * 22, -126);
    ctx.quadraticCurveTo(i * 26, -74, i * 24, -22);
    ctx.stroke();
  }
  ctx.beginPath();
  ctx.ellipse(-34, -98, 42, 20, -0.32, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(255, 232, 204, 0.25)';
  ctx.fill();
  ctx.restore();
  traceBeanieDome();
  drawInkStroke(ctx, 5);

  // Folded ribbed cuff
  const traceBeanieCuff = () => {
    ctx.beginPath();
    ctx.moveTo(-108, -28);
    ctx.quadraticCurveTo(0, -48, 108, -28);
    ctx.quadraticCurveTo(112, -2, 102, 2);
    ctx.quadraticCurveTo(0, -18, -102, 2);
    ctx.quadraticCurveTo(-112, -2, -108, -28);
    ctx.closePath();
  };
  traceBeanieCuff();
  const cuffG = ctx.createLinearGradient(0, -46, 0, 2);
  cuffG.addColorStop(0, IP_PALETTE.beanieLit);
  cuffG.addColorStop(0.45, IP_PALETTE.beanie);
  cuffG.addColorStop(1, IP_PALETTE.beanieDeep);
  ctx.fillStyle = cuffG;
  ctx.fill();
  ctx.save();
  ctx.clip();
  ctx.strokeStyle = 'rgba(110, 26, 6, 0.26)';
  ctx.lineWidth = 2.6;
  for (let x = -92; x <= 92; x += 14) {
    ctx.beginPath();
    ctx.moveTo(x, -42);
    ctx.lineTo(x + 2, 0);
    ctx.stroke();
  }
  ctx.restore();
  traceBeanieCuff();
  drawInkStroke(ctx, 5);
  ctx.restore();

  // --- Signature swaying cream pom-pom ---
  const px = pomSway * 16;
  const py = -134 + Math.abs(pomSway) * 3;
  ctx.save();
  ctx.translate(px, py);
  const pomG = ctx.createRadialGradient(-8, -8, 3, 0, 0, 28);
  pomG.addColorStop(0, '#FFFFFF');
  pomG.addColorStop(0.65, IP_PALETTE.cream);
  pomG.addColorStop(1, IP_PALETTE.creamShade);
  ctx.beginPath();
  ctx.arc(0, 0, 24, 0, Math.PI * 2);
  ctx.fillStyle = pomG;
  ctx.fill();
  drawInkStroke(ctx, 4.5);
  ctx.restore();

  // --- Soft peach blush cheeks ---
  ctx.fillStyle = IP_PALETTE.blush;
  ctx.beginPath();
  ctx.ellipse(-56, 38, 17, 10, -0.08, 0, Math.PI * 2);
  ctx.ellipse(56, 38, 17, 10, 0.08, 0, Math.PI * 2);
  ctx.fill();

  // --- Tired eyebags for awake/sleepy/panic ---
  if (expr === 'awake' || expr === 'sleepy' || expr === 'panic') {
    ctx.strokeStyle = IP_PALETTE.eyebag;
    ctx.lineWidth = 3;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.arc(-38, 22, 16, 0.35, Math.PI - 0.35);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(38, 22, 16, 0.35, Math.PI - 0.35);
    ctx.stroke();
  }

  // --- Eyes ---
  const eyePositions = [-38, 38];
  const ey = 17;
  const effBlink = expr === 'sleeping' || expr === 'calm' ? 1 : blink;
  for (let i = 0; i < 2; i++) {
    const ex = eyePositions[i];
    const side = i === 0 ? -1 : 1;
    ctx.save();
    ctx.translate(ex, ey);
    if (effBlink >= 0.85 || expr === 'sleeping' || expr === 'calm') {
      ctx.beginPath();
      ctx.arc(0, 2, 13, 0.25, Math.PI - 0.25);
      drawInkStroke(ctx, 4.2);
      if (expr === 'sleeping') {
        ctx.beginPath();
        ctx.moveTo(side * 11, 8);
        ctx.lineTo(side * 16, 12);
        drawInkStroke(ctx, 3);
      }
    } else if (expr === 'happy') {
      ctx.beginPath();
      ctx.arc(0, 7, 13, Math.PI + 0.3, -0.3);
      drawInkStroke(ctx, 4.6);
    } else {
      const rY = expr === 'awake' ? 16 : expr === 'panic' ? 17 : expr === 'sleepy' ? 9 : 13.5;
      const rX = expr === 'panic' ? 16 : 13.5;
      // White sclera for expressive wired/panic eyes
      ctx.beginPath();
      ctx.ellipse(0, 0, rX, rY * (1 - effBlink * 0.85), 0, 0, Math.PI * 2);
      ctx.fillStyle = '#FFFFFF';
      ctx.fill();
      drawInkStroke(ctx, 3.6);

      // Pupil
      const pr = expr === 'panic' ? 5.2 : expr === 'awake' ? 7.2 : 8;
      const gx = clamp(lookX, -1, 1) * 5;
      const gy = clamp(lookY, -1, 1) * 4;
      ctx.beginPath();
      ctx.arc(gx, gy, pr, 0, Math.PI * 2);
      ctx.fillStyle = IP_PALETTE.ink;
      ctx.fill();

      // Catchlights
      ctx.beginPath();
      ctx.arc(gx - pr * 0.35, gy - pr * 0.38, Math.max(1.8, pr * 0.36), 0, Math.PI * 2);
      ctx.fillStyle = '#FFFFFF';
      ctx.fill();
      if (expr !== 'panic') {
        ctx.beginPath();
        ctx.arc(gx + pr * 0.3, gy + pr * 0.32, 1.8, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(255,255,255,0.85)';
        ctx.fill();
      }

      // Droopy upper eyelid for sleepy / thinking
      if (expr === 'sleepy' || expr === 'thinking') {
        ctx.beginPath();
        ctx.rect(-rX - 2, -rY - 2, (rX + 2) * 2, rY * (expr === 'sleepy' ? 0.92 : 0.55));
        ctx.fillStyle = IP_PALETTE.cream;
        ctx.fill();
        ctx.beginPath();
        ctx.moveTo(-rX - 1, expr === 'sleepy' ? -1 : -5);
        ctx.lineTo(rX + 1, expr === 'sleepy' ? -1 : -5);
        drawInkStroke(ctx, 3.6);
      }
    }
    ctx.restore();
  }

  // --- Eyebrows ---
  ctx.save();
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = 4.2;
  ctx.lineCap = 'round';
  if (expr === 'panic' || expr === 'awake') {
    const by = expr === 'panic' ? -18 : -11;
    ctx.beginPath();
    ctx.moveTo(-54, by + 5);
    ctx.quadraticCurveTo(-40, by - 9, -22, by + 2);
    ctx.moveTo(22, by + 2);
    ctx.quadraticCurveTo(40, by - 9, 54, by + 5);
    ctx.stroke();
  } else if (expr === 'thinking') {
    ctx.beginPath();
    ctx.moveTo(-52, -7);
    ctx.lineTo(-24, -4);
    ctx.moveTo(24, -14);
    ctx.quadraticCurveTo(40, -22, 54, -12);
    ctx.stroke();
  } else if (expr === 'sleepy') {
    ctx.beginPath();
    ctx.moveTo(-52, -4);
    ctx.lineTo(-24, -10);
    ctx.moveTo(24, -10);
    ctx.lineTo(52, -4);
    ctx.stroke();
  }
  ctx.restore();

  // --- Oversized Round Brass Glasses (iconic IP trait!) ---
  for (const gx of [-38, 38]) {
    ctx.save();
    ctx.beginPath();
    ctx.arc(gx, 18, 31, 0, Math.PI * 2);
    ctx.fillStyle = lensAlert > 0
      ? `rgba(255, 75, 75, ${0.14 + lensAlert * 0.2})`
      : 'rgba(255, 250, 232, 0.16)';
    ctx.fill();

    // Lens reflection clip
    ctx.save();
    ctx.clip();
    ctx.beginPath();
    ctx.moveTo(gx - 28, 34);
    ctx.lineTo(gx + 10, -20);
    ctx.lineTo(gx + 22, -20);
    ctx.lineTo(gx - 16, 34);
    ctx.closePath();
    ctx.fillStyle = 'rgba(255, 255, 255, 0.34)';
    ctx.fill();

    if (lensAlert > 0.05) {
      ctx.strokeStyle = `rgba(255, 92, 92, ${lensAlert * 0.85})`;
      ctx.lineWidth = 2.6;
      const r = 10 + ((t * 42) % 22);
      ctx.beginPath();
      ctx.arc(gx, 18, r, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.restore();

    // Gold frame
    ctx.beginPath();
    ctx.arc(gx, 18, 31, 0, Math.PI * 2);
    ctx.strokeStyle = IP_PALETTE.ink;
    ctx.lineWidth = 8.4;
    ctx.stroke();
    ctx.strokeStyle = IP_PALETTE.glasses;
    ctx.lineWidth = 4.6;
    ctx.stroke();
    ctx.restore();
  }
  // Glasses bridge
  ctx.beginPath();
  ctx.arc(0, 16, 10, Math.PI + 0.35, -0.35);
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = 7.4;
  ctx.stroke();
  ctx.strokeStyle = IP_PALETTE.glasses;
  ctx.lineWidth = 4;
  ctx.stroke();

  // --- Tiny cute nose ---
  ctx.beginPath();
  ctx.ellipse(0, 34, 5.2, 3.6, 0, 0, Math.PI * 2);
  ctx.fillStyle = '#B87C6A';
  ctx.fill();

  // --- Audio-reactive Mouth ---
  ctx.save();
  ctx.translate(0, 52);
  const openAmt = (expr === 'sleeping' || expr === 'calm') ? 0 : clamp(talk * 1.35, 0, 1);
  if (expr === 'panic') {
    ctx.beginPath();
    ctx.ellipse(0, 2, 13, 9 + openAmt * 6, 0, 0, Math.PI * 2);
    ctx.fillStyle = '#6B2B2C';
    ctx.fill();
    drawInkStroke(ctx, 3.8);
    ctx.beginPath();
    ctx.ellipse(0, 8 + openAmt * 3, 7, 4, 0, Math.PI, Math.PI * 2);
    ctx.fillStyle = '#EE7F7F';
    ctx.fill();
  } else if (openAmt > 0.22) {
    const mh = 5 + openAmt * 11;
    ctx.beginPath();
    ctx.moveTo(-11, -1);
    ctx.quadraticCurveTo(0, -3, 11, -1);
    ctx.quadraticCurveTo(10, mh, 0, mh);
    ctx.quadraticCurveTo(-10, mh, -11, -1);
    ctx.closePath();
    ctx.fillStyle = '#6E2D2C';
    ctx.fill();
    drawInkStroke(ctx, 3.6);
    ctx.beginPath();
    ctx.ellipse(0, mh * 0.72, 6, 3.2, 0, 0, Math.PI * 2);
    ctx.fillStyle = '#F2928E';
    ctx.fill();
  } else if (expr === 'happy' || expr === 'calm' || expr === 'sleeping') {
    ctx.beginPath();
    ctx.moveTo(-11, -1);
    ctx.quadraticCurveTo(-5, 7, 0, 1);
    ctx.quadraticCurveTo(5, 7, 11, -1);
    drawInkStroke(ctx, 3.8);
  } else if (expr === 'awake' || expr === 'sleepy') {
    // Slightly stressed squiggly mouth
    ctx.beginPath();
    ctx.moveTo(-12, 2);
    ctx.bezierCurveTo(-5, -4, 4, 5, 12, 0);
    drawInkStroke(ctx, 3.8);
  } else {
    ctx.beginPath();
    ctx.moveTo(-8, 1);
    ctx.quadraticCurveTo(0, 5, 10, -2);
    drawInkStroke(ctx, 3.8);
  }
  ctx.restore();

  // --- Sweat drop (panic/stress) ---
  if (sweat) {
    const dy = (Math.sin(t * 6) + 1) * 4;
    ctx.save();
    ctx.translate(82, -2 + dy);
    ctx.beginPath();
    ctx.moveTo(0, -16);
    ctx.bezierCurveTo(12, 2, 10, 16, 0, 16);
    ctx.bezierCurveTo(-10, 16, -12, 2, 0, -16);
    ctx.closePath();
    ctx.fillStyle = IP_PALETTE.sweat;
    ctx.fill();
    drawInkStroke(ctx, 3);
    ctx.beginPath();
    ctx.arc(-3, 6, 2.5, 0, Math.PI * 2);
    ctx.fillStyle = '#FFFFFF';
    ctx.fill();
    ctx.restore();
  }

  ctx.restore();
}

function drawArm(ctx, sx, sy, ex, ey, hx, hy, strokeW = 5) {
  // Sleeve outer stroke
  ctx.save();
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(sx, sy);
  ctx.quadraticCurveTo(ex, ey, hx, hy);
  ctx.strokeStyle = IP_PALETTE.ink;
  ctx.lineWidth = 38;
  ctx.stroke();

  ctx.strokeStyle = IP_PALETTE.hoodie;
  ctx.lineWidth = 28;
  ctx.stroke();

  // Ribbed cuff near paw
  ctx.beginPath();
  ctx.arc(hx, hy, 15, 0, Math.PI * 2);
  ctx.fillStyle = IP_PALETTE.cream;
  ctx.fill();
  drawInkStroke(ctx, 4.2);

  // Tiny pink paw highlight
  ctx.beginPath();
  ctx.arc(hx, hy + 1, 5, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(243, 158, 147, 0.55)';
  ctx.fill();
  ctx.restore();
}

/**
 * Full standing / expressive A-Ju rig.
 * Origin (x, y) = feet baseline center.
 */
export function drawAJu(ctx, x, y, scale = 1, state = {}) {
  const {
    t = 0,
    breath = 0,
    pose = 'idle', // idle | pointRight | panic | thinking | wave
    shadow = true,
  } = state;

  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);

  // Ground contact shadow
  if (shadow) {
    ctx.beginPath();
    ctx.ellipse(0, 0, 82, 16, 0, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(20, 16, 26, 0.24)';
    ctx.fill();
  }

  const bob = Math.sin(t * 2.4) * 3.5 + breath * -5;
  const sqX = 1 - Math.sin(t * 2.4) * 0.015;
  const sqY = 1 + Math.sin(t * 2.4) * 0.015;

  // --- Legs & Sneakers ---
  for (const side of [-1, 1]) {
    const lx = side * 28;
    // Pant leg
    roundRect(ctx, lx - 18, -68, 36, 48, 12);
    ctx.fillStyle = IP_PALETTE.pants;
    ctx.fill();
    drawInkStroke(ctx, 4.6);

    // Chunky sneaker
    ctx.save();
    ctx.translate(lx + side * 6, -12);
    roundRect(ctx, -26, -16, 54, 24, 12);
    ctx.fillStyle = IP_PALETTE.cream;
    ctx.fill();
    drawInkStroke(ctx, 4.6);
    // Tangerine accent stripe
    roundRect(ctx, -16, -9, 28, 7, 3.5);
    ctx.fillStyle = IP_PALETTE.beanie;
    ctx.fill();
    ctx.restore();
  }

  // --- Torso (chubby hoodie with kangaroo pocket) ---
  ctx.save();
  ctx.translate(0, -64 + bob);
  ctx.scale(sqX, sqY);

  // Arms behind or in front depending on pose
  if (pose === 'pointRight') {
    drawArm(ctx, -56, -86, -84, -46, -68, -14);
    drawArm(ctx, 56, -86, 98, -112, 126, -138);
  } else if (pose === 'panic') {
    const shk = Math.sin(t * 28) * 5;
    drawArm(ctx, -56, -86, -96, -118, -86 + shk, -168);
    drawArm(ctx, 56, -86, 96, -118, 86 - shk, -168);
  } else if (pose === 'thinking') {
    drawArm(ctx, -56, -86, -84, -48, -66, -18);
    drawArm(ctx, 56, -86, 92, -74, 42, -108);
  } else if (pose === 'wave') {
    const wv = Math.sin(t * 7) * 18;
    drawArm(ctx, -56, -86, -84, -46, -68, -14);
    drawArm(ctx, 56, -86, 102, -124, 118 + wv, -172);
  } else {
    drawArm(ctx, -56, -86, -84, -48, -72, -14);
    drawArm(ctx, 56, -86, 84, -48, 72, -14);
  }

  // Hoodie body
  ctx.beginPath();
  ctx.moveTo(-64, -100);
  ctx.bezierCurveTo(-76, -34, -72, 10, -46, 12);
  ctx.lineTo(46, 12);
  ctx.bezierCurveTo(72, 10, 76, -34, 64, -100);
  ctx.quadraticCurveTo(0, -118, -64, -100);
  ctx.closePath();
  const hG = ctx.createLinearGradient(-50, -110, 60, 12);
  hG.addColorStop(0, IP_PALETTE.hoodieLit);
  hG.addColorStop(0.55, IP_PALETTE.hoodie);
  hG.addColorStop(1, IP_PALETTE.hoodieDeep);
  ctx.fillStyle = hG;
  ctx.fill();
  drawInkStroke(ctx, 5);

  // Inner cream shirt peek
  ctx.beginPath();
  ctx.moveTo(-26, -104);
  ctx.quadraticCurveTo(0, -82, 26, -104);
  ctx.closePath();
  ctx.fillStyle = IP_PALETTE.tee;
  ctx.fill();
  drawInkStroke(ctx, 4);

  // Front kangaroo pocket
  ctx.beginPath();
  ctx.moveTo(-38, -28);
  ctx.lineTo(38, -28);
  ctx.lineTo(44, -2);
  ctx.quadraticCurveTo(0, 6, -44, -2);
  ctx.closePath();
  ctx.fillStyle = 'rgba(20, 44, 38, 0.28)';
  ctx.fill();
  drawInkStroke(ctx, 3.6);

  // Drawstrings + brass aglets
  ctx.strokeStyle = IP_PALETTE.cream;
  ctx.lineWidth = 4.5;
  ctx.lineCap = 'round';
  const sw = state.pomSway ? state.pomSway * 6 : Math.sin(t * 2.1) * 3;
  for (const s of [-1, 1]) {
    const tx = s * 13 + sw;
    ctx.beginPath();
    ctx.moveTo(s * 14, -90);
    ctx.quadraticCurveTo(s * 15 + sw * 0.5, -68, tx, -52);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(tx, -50, 3.6, 0, Math.PI * 2);
    ctx.fillStyle = IP_PALETTE.glasses;
    ctx.fill();
  }

  // --- Head ---
  ctx.save();
  ctx.translate(0, -182);
  drawAJuHead(ctx, state);
  ctx.restore();

  ctx.restore();
  ctx.restore();
}

/**
 * Dedicated side/3-quarter IN-BED pose — REAL plush pillow supporting the head!
 * Eliminates floating heads completely.
 * Origin (x, y) = mattress top-left baseline center.
 */
export function drawAJuInBed(ctx, x, y, scale = 1, state = {}) {
  const {
    t = 0,
    expr = 'awake',
    quiltColor = '#466B8B',
    quiltDeep = '#2D4862',
    quiltLit = '#6791B4',
    breath = 0,
  } = state;

  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);

  // Wooden bed headboard + frame
  roundRect(ctx, -310, -210, 44, 290, 14);
  const woodG = ctx.createLinearGradient(-310, -210, -266, 80);
  woodG.addColorStop(0, '#7E5438');
  woodG.addColorStop(1, '#523421');
  ctx.fillStyle = woodG;
  ctx.fill();
  drawInkStroke(ctx, 5);

  // Bed base rail + feet
  roundRect(ctx, -290, -18, 620, 74, 16);
  ctx.fillStyle = '#5E3D28';
  ctx.fill();
  drawInkStroke(ctx, 5);
  for (const lx of [-265, 275]) {
    roundRect(ctx, lx, 52, 28, 38, 6);
    ctx.fillStyle = '#4A2F1E';
    ctx.fill();
    drawInkStroke(ctx, 4.5);
  }

  // Thick cozy cream mattress
  roundRect(ctx, -278, -56, 596, 56, 18);
  const matG = ctx.createLinearGradient(0, -56, 0, 0);
  matG.addColorStop(0, '#FDF5E6');
  matG.addColorStop(1, '#DFD2BD');
  ctx.fillStyle = matG;
  ctx.fill();
  drawInkStroke(ctx, 5);

  // Real plush indented pillow (head rests squarely IN it!)
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(-266, -42);
  ctx.bezierCurveTo(-278, -118, -220, -148, -158, -138);
  // Subtle dip where head sinks into pillow
  ctx.quadraticCurveTo(-125, -124, -84, -128);
  ctx.bezierCurveTo(-40, -128, -28, -72, -38, -36);
  ctx.quadraticCurveTo(-150, -22, -266, -42);
  ctx.closePath();
  const pilG = ctx.createLinearGradient(-220, -140, -60, -28);
  pilG.addColorStop(0, '#FFFDF9');
  pilG.addColorStop(0.65, '#F3E9D8');
  pilG.addColorStop(1, '#D9CCB7');
  ctx.fillStyle = pilG;
  ctx.fill();
  drawInkStroke(ctx, 4.8);
  // Soft crease line inside pillow
  ctx.beginPath();
  ctx.moveTo(-232, -88);
  ctx.quadraticCurveTo(-202, -78, -190, -96);
  ctx.strokeStyle = 'rgba(120, 102, 86, 0.3)';
  ctx.lineWidth = 3.2;
  ctx.lineCap = 'round';
  ctx.stroke();
  ctx.restore();

  // Head resting solidly on pillow center (-144, -112)
  ctx.save();
  ctx.translate(-142, -114 + breath * -2);
  ctx.rotate(expr === 'sleeping' ? -0.18 : -0.06);
  ctx.scale(0.84, 0.84);
  drawAJuHead(ctx, { ...state, tilt: 0 });
  ctx.restore();

  // Breathing plump duvet quilt draping over torso & feet
  const qRise = Math.sin(t * 1.9) * 5 + breath * 10;
  const traceQuilt = () => {
    ctx.beginPath();
    ctx.moveTo(-78, -76 - qRise * 0.4);
    ctx.bezierCurveTo(-20, -138 - qRise, 145, -132 - qRise, 255, -88);
    ctx.bezierCurveTo(308, -68, 326, -34, 314, -4);
    ctx.quadraticCurveTo(120, 10, -82, -10);
    ctx.bezierCurveTo(-96, -34, -92, -62, -78, -76 - qRise * 0.4);
    ctx.closePath();
  };
  ctx.save();
  traceQuilt();
  const qG = ctx.createLinearGradient(0, -140, 0, 8);
  qG.addColorStop(0, quiltLit);
  qG.addColorStop(0.5, quiltColor);
  qG.addColorStop(1, quiltDeep);
  ctx.fillStyle = qG;
  ctx.fill();

  // Quilted wave fold highlights
  ctx.save();
  ctx.clip();
  ctx.strokeStyle = 'rgba(255,255,255,0.16)';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(-50, -96 - qRise * 0.5);
  ctx.quadraticCurveTo(95, -124 - qRise, 250, -76);
  ctx.stroke();

  ctx.strokeStyle = 'rgba(15,24,38,0.22)';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(45, -110 - qRise);
  ctx.quadraticCurveTo(32, -48, 52, -4);
  ctx.moveTo(160, -108 - qRise);
  ctx.quadraticCurveTo(150, -50, 166, -4);
  ctx.stroke();
  ctx.restore();
  traceQuilt();
  drawInkStroke(ctx, 5);

  // Folded cream quilt collar edge
  ctx.beginPath();
  ctx.moveTo(-78, -76 - qRise * 0.4);
  ctx.quadraticCurveTo(-50, -106 - qRise * 0.6, -24, -102 - qRise * 0.5);
  ctx.quadraticCurveTo(-48, -50, -44, -8);
  ctx.lineTo(-82, -10);
  ctx.closePath();
  ctx.fillStyle = '#FBF2E1';
  ctx.fill();
  drawInkStroke(ctx, 4.5);

  // Cute tucked cream paw gripping quilt edge
  ctx.beginPath();
  ctx.ellipse(-48, -94 - qRise * 0.5, 22, 14, -0.35, 0, Math.PI * 2);
  ctx.fillStyle = IP_PALETTE.cream;
  ctx.fill();
  drawInkStroke(ctx, 4.2);

  ctx.restore();
  ctx.restore();
}
