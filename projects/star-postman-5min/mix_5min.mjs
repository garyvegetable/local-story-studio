import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { resolveAudioAsset } from '../../scripts/b-audio-mixer.mjs';

const projectDir = path.dirname(fileURLToPath(import.meta.url));
const timings = JSON.parse(fs.readFileSync(path.join(projectDir, 'timings.json'), 'utf8'));
const duration = timings.duration;
const shots = timings.shots;

const voiceFile = path.join(projectDir, 'narration.wav');
const piano1 = path.join(projectDir, 'audio', 'meditation_impromptu_01.mp3');
const piano2 = path.join(projectDir, 'audio', 'deep_relaxation.mp3');
const rainL = resolveAudioAsset('ylmir-rain/1.ogg', false);
const rainR = resolveAudioAsset('ylmir-rain/3.ogg', false);
const pageFlip = resolveAudioAsset('kenney-rpg/bookFlip1.ogg', false);
const softChime = resolveAudioAsset('kenney-interface/confirmation_001.ogg', false);

const useDualPiano = fs.existsSync(piano1) && fs.existsSync(piano2) && fs.statSync(piano2).size > 500000;
if (!fs.existsSync(piano1) || fs.statSync(piano1).size < 500000) {
  throw new Error(`Missing valid piano lullaby track: ${piano1}`);
}

const outWav = path.join(projectDir, 'mixed_5min.wav');
const silentMp4 = path.join(projectDir, 'silent.mp4');
const finalMp4 = path.join(projectDir, 'taozi_huahua_bedtime_1080p_warm080.mp4');

const args = ['-y', '-v', 'error'];
const filters = [];
let idx = 0;

// 0) Warm silky bedtime vocal polish (no harsh sibilance, light 2:1 compression keeps whispers clear)
args.push('-i', voiceFile);
filters.push(
  `[${idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
  `highpass=f=85,lowpass=f=11000,acompressor=threshold=-32dB:ratio=2.4:attack=35:release=340:makeup=2.5,` +
  `apad=whole_dur=${duration.toFixed(3)},asplit=2[v_main][v_sc]`
);
idx++;

// 1) Real acoustic CC-BY-4.0 piano lullaby bed — gentle -3 to -5 dB ducking (NO mid-range EQ hole!)
const fadeOutStart = Math.max(2.0, duration - 12.0).toFixed(3);
if (useDualPiano) {
  const splitPt = duration * 0.54;
  const xfadeDur = 8.0;
  args.push('-stream_loop', '-1', '-i', piano1);
  const p1Idx = idx++;
  args.push('-stream_loop', '-1', '-i', piano2);
  const p2Idx = idx++;
  filters.push(
    `[${p1Idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
    `atrim=0:${(splitPt + xfadeDur).toFixed(3)},asetpts=PTS-STARTPTS[p1]`
  );
  filters.push(
    `[${p2Idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
    `atrim=0:${(duration - splitPt + xfadeDur).toFixed(3)},asetpts=PTS-STARTPTS[p2]`
  );
  filters.push(
    `[p1][p2]acrossfade=d=${xfadeDur}:c1=qsin:c2=qsin,atrim=0:${duration.toFixed(3)},` +
    `volume=0.22,afade=t=in:st=0:d=3.0,afade=t=out:st=${fadeOutStart}:d=11.0[bgm_raw]`
  );
} else {
  // Seamless 10s crossfade between two passes of Meditation Impromptu 01 (212.8s -> 313s, zero audible seam!)
  const splitPt = 198.0;
  const xfadeDur = 10.0;
  args.push('-i', piano1);
  const p1Idx = idx++;
  args.push('-i', piano1);
  const p2Idx = idx++;
  filters.push(
    `[${p1Idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
    `atrim=0:${(splitPt + xfadeDur).toFixed(3)},asetpts=PTS-STARTPTS[p1]`
  );
  filters.push(
    `[${p2Idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
    `atrim=0:${(duration - splitPt + xfadeDur).toFixed(3)},asetpts=PTS-STARTPTS[p2]`
  );
  filters.push(
    `[p1][p2]acrossfade=d=${xfadeDur}:c1=qsin:c2=qsin,atrim=0:${duration.toFixed(3)},` +
    `volume=0.22,afade=t=in:st=0:d=3.0,afade=t=out:st=${fadeOutStart}:d=11.0[bgm_raw]`
  );
}
filters.push(
  `[bgm_raw][v_sc]sidechaincompress=threshold=0.03:ratio=2.8:attack=120:release=850:makeup=1.0[bgm_duck]`
);

// 2) Stereo phase-offset CC0 rain ambience hush (26s + 45s different loops = no audible seam!)
args.push('-stream_loop', '-1', '-i', rainL);
const rlIdx = idx++;
args.push('-stream_loop', '-1', '-i', rainR);
const rrIdx = idx++;
filters.push(
  `[${rlIdx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,atrim=0:${duration.toFixed(3)},asetpts=PTS-STARTPTS,lowpass=f=3600[rain_l]`
);
filters.push(
  `[${rrIdx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,atrim=0:${duration.toFixed(3)},asetpts=PTS-STARTPTS,lowpass=f=3600[rain_r]`
);
filters.push(
  `[rain_l][rain_r]join=inputs=2:channel_layout=stereo,volume=0.042,` +
  `afade=t=in:st=0:d=4.5,afade=t=out:st=${fadeOutStart}:d=11.5[rain_bed]`
);

// 3) Subtle clothbound page turns + whisper-soft starlight chimes on station arrivals
const mixLabels = ['[v_main]', '[bgm_duck]', '[rain_bed]'];
const cues = [];
for (const s of shots) {
  if (s.shot >= 2 && s.shot <= 7) {
    cues.push({ time: Math.max(0, s.start - 0.3), file: pageFlip, gain: 0.085, lp: 4500 });
  }
  if (s.shot >= 2 && s.shot <= 5) {
    cues.push({ time: s.start + (s.end - s.start) * 0.45, file: softChime, gain: 0.055, lp: 3800 });
  }
}
for (let i = 0; i < cues.length; i++) {
  const c = cues[i];
  args.push('-i', c.file);
  const ms = Math.round(c.time * 1000);
  filters.push(
    `[${idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,` +
    `asetpts=PTS-STARTPTS,lowpass=f=${c.lp},volume=${c.gain},adelay=${ms}|${ms}[sfx${i}]`
  );
  mixLabels.push(`[sfx${i}]`);
  idx++;
}

filters.push(
  `${mixLabels.join('')}amix=inputs=${mixLabels.length}:duration=first:dropout_transition=0:normalize=0,` +
  `loudnorm=I=-18.5:TP=-2.0:LRA=8,aresample=48000[outa]`
);
args.push('-filter_complex', filters.join(';'), '-map', '[outa]', '-t', duration.toFixed(3), '-c:a', 'pcm_s16le', outWav);
execFileSync('ffmpeg', args, { stdio: 'pipe' });

const report = execFileSync('sh', ['-c', `ffmpeg -hide_banner -nostats -i "${outWav}" -af ebur128=peak=true -f null - 2>&1 | tail -n 14`], { encoding: 'utf8' });

execFileSync('ffmpeg', [
  '-y', '-v', 'error',
  '-i', silentMp4,
  '-i', outWav,
  '-map', '0:v:0', '-map', '1:a:0',
  '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
  '-movflags', '+faststart', '-shortest',
  finalMp4,
], { stdio: 'pipe' });

console.log(JSON.stringify({ finalMp4, useDualPiano, cueCount: cues.length, duration }, null, 2));
console.log('--- EBUR128 ---\n' + report.trim());
