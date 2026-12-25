import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { mixSoundtrack, muxVideoAndAudio } from '../../scripts/b-audio-mixer.mjs';

const projectDir = path.dirname(fileURLToPath(import.meta.url));
const timings = JSON.parse(fs.readFileSync(path.join(projectDir, 'timings.json'), 'utf8'));
const duration = timings.duration;
const byShot = Object.fromEntries(timings.shots.map(s => [s.shot, s]));

// Single timeline: every SFX cue derived directly from timings.json
const cues = [
  { time: Math.max(0, byShot[1].start + 1.55), sfx: 'click', gain: 0.22 },
  { time: byShot[2].start, sfx: 'swish', gain: 0.18 },
  { time: byShot[2].start + 2.2, sfx: 'click', gain: 0.22 },
  { time: byShot[3].start, sfx: 'swish', gain: 0.18 },
  { time: byShot[3].start + 1.1, sfx: 'click', gain: 0.20 },
  { time: byShot[4].start, sfx: 'swish', gain: 0.16 },
  { time: byShot[4].start + 1.5, sfx: 'confirm', gain: 0.22 },
];

const mixedWav = path.join(projectDir, 'mixed.wav');
const finalMp4 = path.join(projectDir, 'zh_mvp_b9_1080p.mp4');

mixSoundtrack({
  voicePath: path.join(projectDir, 'narration.wav'),
  duration,
  bgm: 'bgm-easy-lemon',
  bgmGain: 0.11,
  cues,
  outputAudioPath: mixedWav,
});

muxVideoAndAudio(path.join(projectDir, 'silent.mp4'), mixedWav, finalMp4);
console.log(JSON.stringify({ finalMp4, duration, cueCount: cues.length }));
