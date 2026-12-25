import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { resolveAudioAsset } from '../../scripts/b-audio-mixer.mjs';

const projectDir = path.dirname(fileURLToPath(import.meta.url));
const timings = JSON.parse(fs.readFileSync(path.join(projectDir, 'timings.json'), 'utf8'));
const duration = timings.duration;
const byShot = Object.fromEntries(timings.shots.map(s => [s.shot, s]));
const words = timings.words;

// Lookup exact spoken word timestamp (single timeline contract!)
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
const wordTime = (substr, fallback) => {
  const idx = fullChars.indexOf(substr);
  return idx >= 0 ? charStarts[idx] : fallback;
};

const tClock = wordTime('十一点', byShot[1].start + 0.67);
const tAwake = wordTime('清醒', byShot[1].start + 4.2);
const tExam = wordTime('考核', byShot[2].start + 4.3);
const tAlarm = wordTime('警报', byShot[3].start + 1.0);
const tHeart = wordTime('心跳', byShot[3].start + 3.2);
const tRelax = wordTime('闭眼', byShot[4].start + 1.6);
const tSleepy = wordTime('困意', byShot[4].start + 4.3);

// Story-motivated Foley cues (using exact exported CC0 library recordings)
const cues = [
  { time: Math.max(0, tClock - 0.05), sfx: 'kenney-interface/tick_001.ogg', gain: 0.34 },
  { time: Math.max(0, tClock + 0.45), sfx: 'kenney-interface/tick_002.ogg', gain: 0.30 },
  { time: Math.max(0, tAwake - 0.04), sfx: 'rubberduck-water-40/bubble_01.ogg', gain: 0.25 },
  { time: byShot[2].start, sfx: 'artisticdude-swishes/swish-1.wav', gain: 0.26 },
  { time: byShot[2].start + 0.55, sfx: 'kenney-rpg/bookFlip1.ogg', gain: 0.30 },
  { time: Math.max(0, tExam - 0.04), sfx: 'kenney-rpg/bookClose.ogg', gain: 0.42 },
  { time: byShot[3].start, sfx: 'artisticdude-swishes/swish-1.wav', gain: 0.28 },
  { time: Math.max(0, tAlarm - 0.06), sfx: 'kenney-impact/impactBell_heavy_000.ogg', gain: 0.24, maxDur: 1.6 },
  { time: Math.max(0, tAlarm + 0.08), sfx: 'kenney-interface/error_001.ogg', gain: 0.18 },
  { time: Math.max(0, tHeart), sfx: 'kenney-interface/tick_001.ogg', gain: 0.20 },
  { time: Math.max(0, tHeart + 0.35), sfx: 'kenney-interface/tick_002.ogg', gain: 0.20 },
  { time: byShot[4].start, sfx: 'artisticdude-swishes/swish-1.wav', gain: 0.22 },
  { time: Math.max(0, tRelax), sfx: 'kenney-interface/confirmation_001.ogg', gain: 0.28 },
  { time: Math.max(0, tSleepy), sfx: 'rubberduck-water-40/bubble_01.ogg', gain: 0.18 },
];

const voiceFile = path.join(projectDir, 'narration.wav');
const bgmFile = resolveAudioAsset('bgm-easy-lemon', true);
const outWav = path.join(projectDir, 'mixed_v2_norm.wav');
const silentMp4 = path.join(projectDir, 'silent_v2.mp4');
const finalMp4 = path.join(projectDir, 'aju_sleep_v2_1080p.mp4');

// Build FFmpeg graph with REAL sidechaincompress ducking + -16 LUFS loudnorm
const args = ['-y', '-v', 'error'];
const filters = [];
let idx = 0;

// 0: voice -> split for main mix + sidechain detector
args.push('-i', voiceFile);
filters.push(
  `[${idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
  `apad=whole_dur=${duration.toFixed(3)},asplit=2[v_main][v_sc]`
);
idx++;

// 1: BGM ducked dynamically by voice via sidechaincompress
args.push('-stream_loop', '-1', '-i', bgmFile);
const fadeOut = Math.max(0.5, duration - 1.5).toFixed(3);
filters.push(
  `[${idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
  `atrim=0:${duration.toFixed(3)},asetpts=PTS-STARTPTS,volume=0.22,` +
  `afade=t=in:st=0:d=0.5,afade=t=out:st=${fadeOut}:d=1.4[bgm_raw]`
);
filters.push(
  `[bgm_raw][v_sc]sidechaincompress=threshold=0.03:ratio=6:attack=35:release=320:makeup=1.0[bgm_duck]`
);
idx++;

const mixLabels = ['[v_main]', '[bgm_duck]'];
const validCues = cues.filter(c => Number.isFinite(c.time) && c.time >= 0 && c.time < duration - 0.05);
for (let i = 0; i < validCues.length; i++) {
  const c = validCues[i];
  const f = resolveAudioAsset(c.sfx, false);
  args.push('-i', f);
  const delayMs = Math.round(c.time * 1000);
  const maxD = c.maxDur ? `,atrim=0:${c.maxDur.toFixed(3)},afade=t=out:st=${Math.max(0, c.maxDur - 0.15).toFixed(3)}:d=0.15` : '';
  filters.push(
    `[${idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo${maxD},` +
    `asetpts=PTS-STARTPTS,volume=${c.gain},adelay=${delayMs}|${delayMs}[sfx${i}]`
  );
  mixLabels.push(`[sfx${i}]`);
  idx++;
}

// Mix without dividing volume, then loudnorm to streaming standard -16 LUFS / -1.5 dBTP at exact 48 kHz
filters.push(
  `${mixLabels.join('')}amix=inputs=${mixLabels.length}:duration=first:dropout_transition=0:normalize=0,` +
  `loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[outa]`
);

args.push('-filter_complex', filters.join(';'), '-map', '[outa]', '-t', duration.toFixed(3), '-c:a', 'pcm_s16le', outWav);
execFileSync('ffmpeg', args, { stdio: 'pipe' });

// Measure real integrated LUFS & true peak via ebur128
const report = execFileSync('sh', ['-c', `ffmpeg -hide_banner -nostats -i "${outWav}" -af ebur128=peak=true -f null - 2>&1 | tail -n 14`], { encoding: 'utf8' });

// Mux final 1080p MP4
execFileSync('ffmpeg', [
  '-y', '-v', 'error',
  '-i', silentMp4,
  '-i', outWav,
  '-map', '0:v:0', '-map', '1:a:0',
  '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
  '-movflags', '+faststart', '-shortest',
  finalMp4,
], { stdio: 'pipe' });

console.log(JSON.stringify({ finalMp4, cueCount: validCues.length, markers: { tClock, tAwake, tExam, tAlarm, tHeart, tRelax, tSleepy } }, null, 2));
console.log('--- EBUR128 SUMMARY ---\n' + report.trim());
